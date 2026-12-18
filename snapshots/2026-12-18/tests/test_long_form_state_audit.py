"""长篇状态只读审计：确定性章节检查、跳过策略与 CLI 契约。"""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path

from tools.long_form_state_audit import build_report, main, scan_project_state


def _audit(*, skipped: tuple[str, ...] = (), failed: tuple[str, ...] = ()) -> dict:
    checks = {}
    for name in ("timeline", "characters", "foreshadow", "repetition", "chapter_endings"):
        if name in skipped:
            checks[name] = {"status": "skipped", "checked": False, "reason": "not_configured"}
        elif name in failed:
            checks[name] = {"status": "failed", "checked": False, "error": "boom"}
        else:
            checks[name] = {"status": "executed", "checked": True, "findings": []}
    return {
        "status": "partial" if skipped or failed else "complete",
        "checked": not (skipped or failed),
        "checks": checks,
        "findings": [],
        "llm_calls": 0,
        "auto_rewrite": False,
    }


def _project(tmp_path: Path) -> Path:
    root = tmp_path / "novel"
    (root / "02_章节").mkdir(parents=True)
    return root


def _chapter(root: Path, name: str, body: str | None = "正文内容") -> Path:
    directory = root / "02_章节" / name
    directory.mkdir(parents=True, exist_ok=True)
    if body is not None:
        (directory / "正文.md").write_text(body, encoding="utf-8")
    return directory


def test_scan_hashes_bodies_and_reports_duplicate_empty_missing(tmp_path: Path) -> None:
    root = _project(tmp_path)
    empty = _chapter(root, "第001章", "  \n")
    duplicate = _chapter(root, "第1章", "重复章号正文")
    _chapter(root, "第002章", None)

    state = scan_project_state(root)

    assert state["state_ok"] is False
    assert state["duplicate_chapter_numbers"] == [
        {"chapter": 1, "paths": ["02_章节/第001章", "02_章节/第1章"]}
    ]
    issues = {(item["chapter"], item["reason"]) for item in state["missing_or_empty_body"]}
    assert issues == {(1, "empty_body"), (2, "missing_body")}
    duplicate_hash = hashlib.sha256((duplicate / "正文.md").read_bytes()).hexdigest()
    empty_hash = hashlib.sha256((empty / "正文.md").read_bytes()).hexdigest()
    hashes = {item["sha256"] for item in state["chapter_files"]}
    assert {duplicate_hash, empty_hash} <= hashes
    assert all(item["hash_scope"] == "raw_file_bytes" for item in state["chapter_files"])
    report = build_report(root, runner=lambda *a, **k: _audit())
    assert report["exit_code"] == 1
    assert report["audit_ok"] is True
    assert {item["code"] for item in report["failures"] if item.get("check") == "state"} >= {
        "duplicate_chapter_number", "empty_body", "missing_body"
    }


def test_optional_state_json_is_checked_without_being_required(tmp_path: Path) -> None:
    root = _project(tmp_path)
    chapter = _chapter(root, "第003章")
    (chapter / "system").mkdir()
    (chapter / "system" / "state.json").write_text("{broken", encoding="utf-8")

    invalid = scan_project_state(root)
    assert invalid["state_ok"] is False
    assert any(item["code"] == "invalid_json" for item in invalid["errors"])
    chapter_state = next(
        item for item in invalid["state_files"] if item["path"].endswith("第003章/system/state.json")
    )
    assert chapter_state["exists"] is True
    assert chapter_state["json_parseable"] is False

    (chapter / "system" / "state.json").write_text('{"chapter": 3}', encoding="utf-8")
    (root / "system").mkdir()
    (root / "system" / "project_state.json").write_text("{}", encoding="utf-8")
    valid = scan_project_state(root)
    assert valid["state_ok"] is True
    assert all(item["json_parseable"] is not False for item in valid["state_files"])


def test_skipped_default_fails_but_explicit_allow_only_relaxes_gate(tmp_path: Path) -> None:
    root = _chapter(_project(tmp_path), "第001章")
    runner_calls = []

    def runner(project, *, max_llm_calls):
        runner_calls.append((project, max_llm_calls))
        return _audit(skipped=("timeline", "characters"))

    denied = build_report(root, runner=runner, max_llm_calls=0)
    assert denied["exit_code"] == 1
    assert denied["audit_ok"] is False
    assert denied["state_ok"] is True
    assert {item["check"] for item in denied["skipped"]} == {"timeline", "characters"}
    assert denied["skipped_allowed"] is False

    allowed = build_report(root, runner=runner, allow_skipped=True)
    assert allowed["exit_code"] == 0
    assert allowed["audit_ok"] is False
    assert allowed["skipped_allowed"] is True
    assert any("不等于质量通过" in note for note in allowed["notes"])
    assert runner_calls[-1] == (root, 0)

    optional = _audit(skipped=("timeline",))
    optional["checks"]["timeline"]["required"] = False
    optional_report = build_report(root, runner=lambda *a, **k: optional)
    assert optional_report["exit_code"] == 0
    assert optional_report["audit_ok"] is False


def test_failures_and_unverified_are_separate(tmp_path: Path) -> None:
    root = _chapter(_project(tmp_path), "第001章")
    payload = _audit(failed=("timeline",))
    payload["checks"]["characters"] = {
        "status": "unverified", "checked": False, "reason": "semantic_engine_unavailable"
    }
    report = build_report(root, runner=lambda *a, **k: payload)

    assert report["audit_ok"] is False
    assert [item["check"] for item in report["failures"] if item.get("check")] == ["timeline"]
    assert report["unverified"]["checks"][0]["check"] == "characters"
    assert report["exit_code"] == 1
    assert report["unverified"]["real_model_semantic_review"]["performed"] is False


def test_cli_calls_injected_runner_writes_json_and_returns_codes(
    tmp_path: Path, capsys
) -> None:
    root = _chapter(_project(tmp_path), "第001章")
    output = tmp_path / "report.json"
    calls = []

    def runner(project, *, max_llm_calls):
        calls.append((project, max_llm_calls))
        return _audit()

    code = main(
        ["--project", str(root), "--json", "--output", str(output), "--max-llm-calls", "0"],
        runner=runner,
    )
    assert code == 0
    assert calls == [(root, 0)]
    stdout_report = json.loads(capsys.readouterr().out)
    assert stdout_report["audit_ok"] is True
    assert stdout_report["state_ok"] is True
    assert json.loads(output.read_text(encoding="utf-8"))["audit"]["checked"] is True

    assert main(["--project", str(tmp_path / "missing")], runner=runner) == 2
    assert main(["--project", str(root), "--max-llm-calls", "-1"], runner=runner) == 2

    skipped_code = main(
        ["--project", str(root), "--allow-skipped"],
        runner=lambda *a, **k: _audit(skipped=("timeline",)),
    )
    assert skipped_code == 0
    failed_code = main(
        ["--project", str(root)], runner=lambda *a, **k: _audit(failed=("timeline",))
    )
    assert failed_code == 1


def test_executed_heuristic_coverage_limitations_are_distinct(tmp_path: Path) -> None:
    root = _chapter(_project(tmp_path), "第001章")
    payload = _audit()
    for check in payload["checks"].values():
        check["coverage_complete"] = False
        check["reason"] = "仅完成确定性启发式，未核验完整状态"
    payload["status"] = "partial"

    report = build_report(root, runner=lambda *a, **k: payload)
    assert report["exit_code"] == 0
    assert report["audit_ok"] is False
    assert report["unverified"]["checks"] == []
    assert len(report["limitations"]) == 5
    assert all(item["kind"] == "coverage_limited" for item in report["limitations"])


def test_audit_result_object_and_unexplained_partial_are_not_passed(tmp_path: Path) -> None:
    root = _chapter(_project(tmp_path), "第001章")

    class Result:
        def as_dict(self):
            return _audit()

    assert build_report(root, runner=lambda *a, **k: Result())["exit_code"] == 0
    partial = _audit()
    partial["status"] = "partial"
    report = build_report(root, runner=lambda *a, **k: partial, allow_skipped=True)
    assert report["audit_ok"] is False
    assert report["exit_code"] == 1
    assert report["failures"][0]["check"] == "audit"


def test_script_subprocess_reaches_real_audit_without_writing_project(tmp_path: Path) -> None:
    root = _chapter(_project(tmp_path), "第001章", "足以供确定性审计读取的一段正文。")
    script = Path(__file__).resolve().parents[1] / "tools" / "long_form_state_audit.py"
    process = subprocess.run(
        [sys.executable, str(script), "--project", str(root), "--json", "--allow-skipped"],
        capture_output=True, text=True, encoding="utf-8", timeout=120, check=False,
    )
    assert process.returncode in {0, 1}, process.stderr
    report = json.loads(process.stdout)
    assert report["audit"].get("error") != "No module named 'core'"
    assert set(report["audit"]["checks"]) >= {
        "timeline", "characters", "foreshadow", "repetition", "chapter_endings", "chapters"
    }
    assert report["audit"]["llm_calls"] == 0
    assert not (root / "system" / "final_audit").exists()
