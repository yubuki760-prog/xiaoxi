"""质量扫描按 run-id 隔离产物，避免并发进程互相覆盖。"""

import json

import pytest

from tools import code_quality_scan as scanner


def _fake_scan(label):
    def run(cfg, targets, tools_run, tools_dir, quiet, with_coverage):
        result = {"tool": "ruff", "available": True, "total": 0,
                  "items": [], "ratchet_counts": {"ruff|fake": len(label)}}
        scanner._dump_tool_artifact(tools_dir, "ruff", result)
        return {"ruff": result}, ["ruff"]
    return run


def test_two_run_ids_keep_separate_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(scanner, "load_config", lambda: {
        "scan": {"targets": ["core"], "report_dir": "code_fix_report",
                 "gate_tools": ["ruff"]},
    })
    monkeypatch.setattr(scanner, "resolve_tools", lambda *args: ["ruff"])
    monkeypatch.setattr(scanner, "_apply_baseline",
                        lambda *args, **kwargs: ([], False))
    monkeypatch.setattr(scanner, "_missing_gate_failure", lambda *args: False)

    common = ["--targets", "core", "--quiet", "--report-root", str(tmp_path)]
    monkeypatch.setattr(scanner, "_run_scan_pass", _fake_scan("first"))
    assert scanner.main([*common, "--run-id", "run-a"]) == 0
    monkeypatch.setattr(scanner, "_run_scan_pass", _fake_scan("second-longer"))
    assert scanner.main([*common, "--run-id", "run-b"]) == 0

    first = tmp_path / "runs" / "run-a"
    second = tmp_path / "runs" / "run-b"
    assert (first / "code_quality_report.json").is_file()
    assert (second / "code_quality_report.json").is_file()
    assert json.loads((first / "tools" / "ruff.json").read_text(encoding="utf-8"))[
        "result"]["ratchet_counts"] == {"ruff|fake": 5}
    assert json.loads((second / "tools" / "ruff.json").read_text(encoding="utf-8"))[
        "result"]["ratchet_counts"] == {"ruff|fake": 13}
    latest = json.loads((tmp_path / "tools" / "ruff.json").read_text(encoding="utf-8"))
    assert latest["result"]["ratchet_counts"] == {"ruff|fake": 13}
    assert (tmp_path / "code_quality_report.json").is_file()


@pytest.mark.parametrize("run_id", ["../escape", "a/b", ".", "..", "C:escape"])
def test_unsafe_run_id_rejected(run_id):
    with pytest.raises(SystemExit):
        scanner._parse_scan_args(["--run-id", run_id])
