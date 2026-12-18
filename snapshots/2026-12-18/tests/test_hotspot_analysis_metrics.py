"""热点分析不得把失败伪装成高可维护性或重复统计。"""
from __future__ import annotations

import importlib.util
from pathlib import Path

MODULE_PATH = Path(__file__).resolve().parents[1] / "tools" / "arch_health" / "hotspot_analysis.py"
SPEC = importlib.util.spec_from_file_location("hotspot_analysis_under_test", MODULE_PATH)
hotspot = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(hotspot)


def test_mi_failure_is_unknown_not_perfect(monkeypatch, tmp_path):
    source = tmp_path / "sample.py"
    source.write_text("def ok():\n    return 1\n", encoding="utf-8")
    monkeypatch.setattr(hotspot, "ROOT", tmp_path)
    monkeypatch.setattr(hotspot, "_safe_mi", lambda code: None)

    row = hotspot.analyze_file(source)

    assert row is not None
    assert row["mi"] is None
    totals = hotspot._calc_totals([row])
    assert totals[-1] is None


def test_overlapping_targets_are_deduplicated(monkeypatch, tmp_path):
    package = tmp_path / "pkg"
    package.mkdir()
    source = package / "a.py"
    source.write_text("VALUE = 1\n", encoding="utf-8")
    monkeypatch.setattr(hotspot, "ROOT", tmp_path)

    files = hotspot.iter_py_files(["pkg", "pkg/a.py", "pkg"])

    assert files == [source.resolve()]


def test_invalid_top_and_sort_do_not_crash(monkeypatch):
    top_n, sort_by, _, _ = hotspot._parse_args(["--top", "bad", "--sort", "unknown"])

    assert top_n == 20
    assert sort_by == "risk"
