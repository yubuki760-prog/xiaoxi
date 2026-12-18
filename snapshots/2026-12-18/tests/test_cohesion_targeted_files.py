"""定向扫描的文件目标必须可用，且不能丢失跨文件使用上下文。"""

from __future__ import annotations

import importlib.util
import subprocess
from pathlib import Path

SCANNER = Path(__file__).resolve().parents[1] / "tools" / "code_quality_scan.py"
SPEC = importlib.util.spec_from_file_location("code_quality_scan", SCANNER)
assert SPEC
assert SPEC.loader
scan = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scan)


def test_run_cohesion_accepts_explicit_python_files(monkeypatch, tmp_path) -> None:
    target = tmp_path / "sample.py"
    target.write_text("class Sample:\n    pass\n", encoding="utf-8")
    calls: list[list[str]] = []

    def fake_run(cmd, timeout=900, **kwargs):
        assert timeout == 10
        assert kwargs == {}
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    monkeypatch.setattr(scan, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(scan, "_script_exe", lambda _name: "cohesion.exe")
    monkeypatch.setattr(scan, "_run", fake_run)
    cfg = {"cohesion": {"threshold": 60, "timeout": 10}, "scan": {"max_items": 100}}

    result = scan.run_cohesion(cfg, ["sample.py"])

    assert result["available"] is True
    assert result["total"] == 0
    assert result["failures"] == []
    assert len(calls) == 1
    assert calls[0][1:3] == ["-f", "sample.py"]
    assert calls[0][-2:] == ["-b", "60"]


def test_cohesion_nonzero_without_findings_still_fails(monkeypatch, tmp_path) -> None:
    (tmp_path / "broken.py").write_text("class Broken:\n    pass\n", encoding="utf-8")

    def fake_run(cmd, timeout=900, **kwargs):
        return subprocess.CompletedProcess(cmd, 2, stdout="", stderr="bad input")

    monkeypatch.setattr(scan, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(scan, "_script_exe", lambda _name: "cohesion.exe")
    monkeypatch.setattr(scan, "_run", fake_run)
    cfg = {"cohesion": {"threshold": 60}, "scan": {"max_items": 100}}
    result = scan.run_cohesion(cfg, ["broken.py"])
    assert result["skipped"] is True
    assert "bad input" in result["failures"][0]


def test_real_cohesion_accepts_repository_test_file() -> None:
    cfg = {"cohesion": {"threshold": 60}, "scan": {"max_items": 100}}
    result = scan.run_cohesion(cfg, ["tests/test_cohesion_targeted_files.py"])
    assert result.get("failures") == []
    assert result["total"] == 0


def test_vulture_target_retains_full_context_but_filters_reports(monkeypatch) -> None:
    calls = []
    output = (
        "core/null_objects.py:10: unused variable 'old_arg' (80% confidence)\n"
        "core/other.py:20: unused variable 'other_arg' (90% confidence)\n"
    )

    def fake_run(cmd, timeout=900, **kwargs):
        calls.append(cmd)
        return subprocess.CompletedProcess(cmd, 1, stdout=output, stderr="")

    monkeypatch.setattr(scan, "_run", fake_run)
    cfg = {
        "vulture": {"min_confidence": 80, "whitelist": ".missing-whitelist"},
        "scan": {"max_items": 100, "targets": ["core"]},
    }
    for targets in (
        ["core/null_objects.py"],
        ["tools/code_quality_scan.py", "core/null_objects.py"],
    ):
        calls.clear()
        result = scan.run_vulture(cfg, targets)

        assert calls[0][3] == "core"
        assert result["total"] == 1
        assert result["items"][0]["file"] == "core/null_objects.py"
        assert result["ratchet_counts"] == {"vulture|core/null_objects.py|unused variable": 1}
