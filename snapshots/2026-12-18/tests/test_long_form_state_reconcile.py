"""长篇状态审计对账回归：三方 hash 对账、批注六件套与只读审计链隔离恢复。"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from tools.long_form_state_audit import build_report, scan_project_state

ACCEPTED_STATUS = "accepted_user"


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _audit() -> dict:
    checks = {
        name: {"status": "executed", "checked": True, "findings": []}
        for name in ("timeline", "characters", "foreshadow", "repetition", "chapter_endings")
    }
    return {
        "status": "complete", "checked": True, "checks": checks,
        "findings": [], "llm_calls": 0, "auto_rewrite": False,
    }


def _accepted_project(
    tmp_path: Path, *, body: str = "第一章正文内容", mirror: str | None = None
) -> tuple[Path, str]:
    root = tmp_path / "novel"
    chapter = root / "02_章节" / "第001章"
    (chapter / "system").mkdir(parents=True)
    (root / "04_正文").mkdir(parents=True)
    (chapter / "正文.md").write_text(body, encoding="utf-8")
    accepted = _sha(body)
    state = {
        "chapter": 1, "version": "1.0.0",
        "source_status": ACCEPTED_STATUS, "accepted_hash": accepted,
        "projection_status": "current", "projection_hash": accepted,
    }
    (chapter / "system" / "state.json").write_text(
        json.dumps(state, ensure_ascii=False), encoding="utf-8"
    )
    (chapter / "批注笔记.md").write_text("批注", encoding="utf-8")
    (chapter / "前情叙述.txt").write_text("前情", encoding="utf-8")
    (root / "04_正文" / "第001章.md").write_text(
        body if mirror is None else mirror, encoding="utf-8"
    )
    return root, accepted


def _codes(report: dict) -> set[str]:
    return {item["code"] for item in report["failures"] if item.get("check") == "state"}


def test_healthy_accepted_chapter_has_no_errors(tmp_path: Path) -> None:
    root, _ = _accepted_project(tmp_path)

    state = scan_project_state(root)

    assert state["errors"] == []
    assert state["state_ok"] is True
    report = build_report(root, runner=lambda *a, **k: _audit())
    assert report["exit_code"] == 0
    assert report["state_ok"] is True


def test_accepted_hash_mismatch_is_reported(tmp_path: Path) -> None:
    root, accepted = _accepted_project(tmp_path)
    (root / "02_章节" / "第001章" / "正文.md").write_text("被改写的正文", encoding="utf-8")

    state = scan_project_state(root)

    item = next(e for e in state["errors"] if e["code"] == "accepted_hash_mismatch")
    assert item["chapter"] == 1
    assert item["expected"] == accepted
    assert item["actual"] == _sha("被改写的正文")
    assert state["state_ok"] is False
    assert build_report(root, runner=lambda *a, **k: _audit())["exit_code"] == 1


def test_manuscript_mirror_mismatch_is_reported(tmp_path: Path) -> None:
    """probe hash_projection_mismatch 语义：仅改写 04_正文 镜像必须被判不符。"""
    root, accepted = _accepted_project(tmp_path, mirror="被改写的镜像内容")

    state = scan_project_state(root)

    item = next(e for e in state["errors"] if e["code"] == "manuscript_projection_mismatch")
    assert item["chapter"] == 1
    assert item["path"] == "04_正文/第001章.md"
    assert item["expected"] == accepted
    assert item["actual"] == _sha("被改写的镜像内容")
    assert state["state_ok"] is False


def test_projection_hash_mismatch_when_current_is_reported(tmp_path: Path) -> None:
    root, accepted = _accepted_project(tmp_path)
    state_path = root / "02_章节" / "第001章" / "system" / "state.json"
    data = json.loads(state_path.read_text(encoding="utf-8"))
    data["projection_hash"] = _sha("旧派生源")
    state_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    state = scan_project_state(root)

    item = next(e for e in state["errors"] if e["code"] == "projection_hash_mismatch")
    assert item["expected"] == accepted
    assert item["actual"] == _sha("旧派生源")

    data["projection_status"] = "pending"
    state_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    assert scan_project_state(root)["errors"] == []


def test_missing_acceptance_artifact_is_reported(tmp_path: Path) -> None:
    root, _ = _accepted_project(tmp_path)
    (root / "02_章节" / "第001章" / "批注笔记.md").unlink()

    state = scan_project_state(root)

    item = next(e for e in state["errors"] if e["code"] == "missing_acceptance_artifact")
    assert item["artifact"] == "批注笔记.md"
    assert item["chapter"] == 1
    assert state["state_ok"] is False


def test_runner_quarantine_is_restored_and_reported(tmp_path: Path) -> None:
    root, _ = _accepted_project(tmp_path)
    state_path = root / "02_章节" / "第001章" / "system" / "state.json"
    state_path.write_text("{broken", encoding="utf-8")

    def runner(project, *, max_llm_calls):
        from core.safe_utils import quarantine_corrupt_file

        quarantine_corrupt_file(state_path, "audit-read")
        return _audit()

    report = build_report(root, runner=runner)

    assert state_path.read_text(encoding="utf-8") == "{broken"  # 已还原
    assert not list(root.rglob("*.quarantine.*"))  # 无残留副本
    codes = _codes(report)
    assert "invalid_json" in codes
    assert "audit_quarantine_side_effect" in codes
    side = next(
        item for item in report["failures"] if item.get("code") == "audit_quarantine_side_effect"
    )
    assert side["restored"] is True
    assert side["quarantine"].startswith("02_章节/第001章/system/state.json.quarantine.")
    assert report["state_ok"] is False
    assert report["exit_code"] == 1


def test_real_audit_chain_restores_quarantine_and_fails_gate(tmp_path: Path) -> None:
    """真实 run_project_audit 链路：损坏 state.json 不得被隔离吞掉，门禁必须判失败。"""
    root, _ = _accepted_project(tmp_path)
    state_path = root / "02_章节" / "第001章" / "system" / "state.json"
    state_path.write_text("{broken", encoding="utf-8")
    script = Path(__file__).resolve().parents[1] / "tools" / "long_form_state_audit.py"

    process = subprocess.run(
        [sys.executable, str(script), "--project", str(root), "--json", "--allow-skipped"],
        capture_output=True, text=True, encoding="utf-8", timeout=180, check=False,
    )

    assert process.returncode == 1, process.stderr
    report = json.loads(process.stdout)
    codes = _codes(report)
    assert "invalid_json" in codes
    assert "audit_quarantine_side_effect" in codes
    assert report["state_ok"] is False
    assert state_path.read_text(encoding="utf-8") == "{broken"  # 真实链路隔离后被还原
    assert not list(root.rglob("*.quarantine.*"))
