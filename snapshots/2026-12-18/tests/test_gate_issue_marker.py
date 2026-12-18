from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from tools import gate_issue_marker as marker
from tools import gate_issue_marker_followup as followup


def _report(root: Path, **overrides):
    args: dict[str, Any] = {
        "category": "gate_failure",
        "title": "ruff EM101 core/example.py",
        "dedupe_key": "ruff|core/example.py|EM101",
        "session": "session-a",
        "source": "gate",
        "files": ["core/example.py"],
        "evidence": "baseline 0 -> 1",
        "run_id": "run-1",
    }
    args.update(overrides)
    return marker.report_issue(root, **args)


def _one_issue_file(tmp_path: Path) -> Path:
    files = list((tmp_path / "test_output/gate_issues").glob("GI-*.json"))
    assert len(files) == 1
    return files[0]


def _assert_board(tmp_path: Path, issue_id: str) -> None:
    board = (tmp_path / "test_output/gate_issues/BOARD.md").read_text(encoding="utf-8")
    assert not board.startswith('"')
    assert board.startswith("# 总闸与重复事项看板")
    assert issue_id in board
    assert "ruff EM101" in board


def test_duplicate_report_merges_and_keeps_one_file(tmp_path):
    first = _report(tmp_path)
    second = _report(tmp_path, session="session-b", run_id="run-2")

    assert first["created"] is True
    assert second["created"] is False
    assert second["duplicate"] is True
    assert second["issue"]["issue_id"] == first["issue"]["issue_id"]
    assert second["issue"]["occurrence_count"] == 2
    assert second["issue"]["duplicate_count"] == 1
    assert second["issue"]["reporters"][-1]["session"] == "session-b"
    repeated = _report(tmp_path, session="session-b", run_id="run-1")
    assert repeated.get("idempotent") is True
    assert repeated["issue"]["occurrence_count"] == 2
    _one_issue_file(tmp_path)
    _assert_board(tmp_path, first["issue"]["issue_id"])


def _complete_with_evidence(tmp_path: Path, issue_id: str) -> dict:
    return marker.complete_issue(
        tmp_path, issue_id, session="gate-session",
        resolution="修复异常消息并补充回归",
        evidence=["pytest tests/test_example.py -q: 3 passed"],
        changed_files=["core/example.py"],
    )


def _assert_completed(completed: dict) -> None:
    assert completed["status"] == "completed"
    assert completed["completed_at"]
    assert completed["resolution"]["summary"].startswith("修复")


def _assert_recurrence(duplicate: dict) -> None:
    assert duplicate["issue"]["status"] == "completed"
    assert duplicate["issue"]["needs_attention"] is True
    assert duplicate["issue"]["recurrence_count"] == 1


def test_claim_complete_and_completed_duplicate_does_not_reopen(tmp_path):
    issue_id = _report(tmp_path)["issue"]["issue_id"]
    claimed = marker.claim_issue(tmp_path, issue_id, session="gate-session")
    assert claimed["status"] == "in_progress"

    with pytest.raises(marker.MarkerError, match=r"已被.*认领"):
        marker.claim_issue(tmp_path, issue_id, session="other-session")

    _assert_completed(_complete_with_evidence(tmp_path, issue_id))
    _assert_recurrence(_report(tmp_path, session="session-b", run_id="old-run"))

    reopened = marker.reopen_issue(
        tmp_path, issue_id, session="gate-session", reason="新 run-2 再次失败"
    )
    assert reopened["status"] == "open"
    assert reopened["resolution"] is None
    assert reopened["history"][-1]["from_status"] == "completed"


def test_same_session_claim_and_complete_are_idempotent(tmp_path):
    issue_id = _report(tmp_path)["issue"]["issue_id"]
    marker.claim_issue(tmp_path, issue_id, session="gate")
    marker.claim_issue(tmp_path, issue_id, session="gate")
    first = marker.complete_issue(
        tmp_path, issue_id, session="gate", resolution="done", evidence=["gate pass"]
    )
    second = marker.complete_issue(
        tmp_path, issue_id, session="gate", resolution="done", evidence=["gate pass"]
    )
    assert first["status"] == second["status"] == "completed"
    assert second["idempotent"] is True
    assert len(second["history"]) == len(first["history"])


def test_mark_duplicate_links_existing_issues_and_completes_duplicate(tmp_path):
    canonical = _report(tmp_path, dedupe_key="same-root", title="同一根因")["issue"]["issue_id"]
    duplicate = _report(tmp_path, dedupe_key="other-report", title="重复报告")["issue"]["issue_id"]

    result = marker.mark_duplicate(
        tmp_path, duplicate, canonical_id=canonical, session="gate", note="同一 EM101"
    )
    assert result["status"] == "completed"
    assert result["resolution"]["duplicate_of"] == canonical
    canonical_issue = marker.load_issue(tmp_path, canonical)
    assert duplicate in canonical_issue["related_issue_ids"]


def test_invalid_dedupe_identity_does_not_overwrite_existing(tmp_path):
    first = _report(tmp_path)
    path = marker.issue_path(tmp_path, first["issue"]["issue_id"])
    original = json.loads(path.read_text(encoding="utf-8"))
    original["title"] = "手工保留标题"
    path.write_text(json.dumps(original), encoding="utf-8")

    # 同 key 正常合并；损坏文件必须 fail-closed，不能被新报告覆盖。
    broken = json.loads(path.read_text(encoding="utf-8"))
    broken["schema_version"] = 999
    path.write_text(json.dumps(broken), encoding="utf-8")
    with pytest.raises(marker.MarkerError, match="不支持的 schema"):
        _report(tmp_path)


def test_ingest_gate_report_dedupes_failed_tests(tmp_path):
    report = tmp_path / "gate.json"
    payload = {"results": [
        {"name": "完整 pytest", "success": False, "returncode": 1,
         "tail": "FAILED tests/test_a.py::test_x - AssertionError\nFAILED tests/test_b.py::test_y"},
        {"name": "ruff", "success": False, "returncode": 1, "tail": "EM101 core/a.py:1"},
        {"name": "语法", "success": True, "returncode": 0, "tail": "ok"},
    ]}
    report.write_text(json.dumps(payload), encoding="utf-8")
    first = marker.ingest_gate_report(tmp_path, report, run_id="run-1")
    second = marker.ingest_gate_report(tmp_path, report, run_id="run-2")
    assert first["failed_count"] == 3
    assert len(first["created"]) == 3
    assert len(second["merged"]) == 3
    assert len(marker.list_issues(tmp_path, status="all")) == 3


def test_handoff_card_created_and_completion_synced(tmp_path):
    reported = _report(tmp_path, priority="high", note="从真实 CLI 复现")
    issue_id = reported["issue"]["issue_id"]
    card = tmp_path / "test_output/gate_issues/handoffs" / f"{issue_id}.md"
    assert card.is_file()
    text = card.read_text(encoding="utf-8")
    assert issue_id in text
    assert "high" in text
    assert "core/example.py" in text
    assert "baseline 0 -> 1" in text
    assert "从真实 CLI 复现" in text
    assert "待复验" in text

    _complete_with_evidence(tmp_path, issue_id)
    text = card.read_text(encoding="utf-8")
    assert "completed" in text
    assert "修复异常消息并补充回归" in text
    assert "3 passed" in text
    assert "core/example.py" in text


def test_recheck_failure_reopens_and_blocked_keeps_completion_with_attention(tmp_path):
    issue_id = _report(tmp_path)["issue"]["issue_id"]
    _complete_with_evidence(tmp_path, issue_id)

    failed = followup.recheck_issue(
        tmp_path, issue_id, session="later-session", result="fail",
        evidence="重跑仍出现 TypeError",
    )
    assert failed["status"] == "open"
    assert failed["owner_session"] == ""
    assert failed["resolution"] is None
    assert failed["rechecks"][-1]["result"] == "fail"
    assert failed["recurrence_count"] == 1
    card = (tmp_path / "test_output/gate_issues/handoffs" / f"{issue_id}.md").read_text(encoding="utf-8")
    assert "FAIL" in card
    assert "重跑仍出现 TypeError" in card

    _complete_with_evidence(tmp_path, issue_id)
    blocked = followup.recheck_issue(
        tmp_path, issue_id, session="later-session", result="blocked",
        evidence="文件被其他会话锁定",
    )
    assert blocked["status"] == "completed"
    assert blocked["needs_attention"] is True
    assert blocked["rechecks"][-1]["result"] == "blocked"


def test_recheck_due_lists_recent_completed_and_attention_items(tmp_path):
    first = _report(tmp_path, title="已修复 A")["issue"]["issue_id"]
    second = _report(tmp_path, title="待处理 B")["issue"]["issue_id"]
    _complete_with_evidence(tmp_path, first)

    due = followup.recheck_due(tmp_path, limit=10)
    ids = {item["issue_id"] for item in due}
    assert first in ids
    assert second in ids
    assert all("handoff_path" in item for item in due)


def test_cross_process_same_key_creates_exactly_one_issue(tmp_path):
    tool = Path(__file__).resolve().parent.parent / "tools" / "gate_issue_marker.py"
    command = [
        sys.executable,
        str(tool),
        "--root",
        str(tmp_path),
        "report",
        "--category",
        "duplicate",
        "--title",
        "重复失败",
        "--dedupe-key",
        "duplicate:test-x",
        "--session",
        "worker",
    ]
    processes = [subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(6)]
    outputs = []
    for process in processes:
        stdout, stderr = process.communicate(timeout=30)
        assert process.returncode == 0, stderr.decode("utf-8", errors="replace")
        outputs.append(json.loads(stdout.decode("utf-8")))

    assert len({item["issue"]["issue_id"] for item in outputs}) == 1
    issue_files = list((tmp_path / "test_output/gate_issues").glob("GI-*.json"))
    assert len(issue_files) == 1
    payload = json.loads(issue_files[0].read_text(encoding="utf-8"))
    assert payload["occurrence_count"] == 6
