"""文件体积守卫：新文件、存量大文件、普通增长、豁免与 CLI 接线测试。"""
from __future__ import annotations

import importlib
import importlib.util
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

from tools import baseline_shard_store, file_size_baseline_ops

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "file_size_guard.py"


def _load_tool():
    # 与直接运行 tools/file_size_guard.py 不同，spec 加载不会自动把 tools/ 加入 sys.path。
    tools_dir = str(TOOL.parent)
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    spec = importlib.util.spec_from_file_location("tools_file_size_guard", TOOL)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


guard = _load_tool()


def _settings(**overrides):
    values = {"max_new_lines": 100, "large_file_threshold": 200, "max_growth_lines": 20,
              "targets": ("core",), "exclude_parts": ("__pycache__",), "exclude_globs": ()}
    values.update(overrides)
    return guard.Settings(**values)


def _baseline(lines: int) -> dict:
    return {"files": {"core/example.py": {"lines": lines, "sha256": "x"}}}


def test_new_file_over_limit_fails_without_grandfathering():
    violations = guard.collect_violations({"core/new.py": 101}, {"files": {}}, _settings())
    assert [v.code for v in violations] == ["NEW_FILE_TOO_LARGE"]
    assert violations[0].limit == 100


def test_small_unbaselined_file_must_register_explicitly():
    violations = guard.collect_violations({"core/new.py": 80}, {"files": {}}, _settings())
    assert [v.code for v in violations] == ["NEW_FILE_UNBASELINED"]
    assert guard.collect_violations(
        {"core/new.py": 80}, {"files": {}}, _settings(), registering=True,
    ) == []


def test_initial_bootstrap_grandfathers_existing_files_only_once():
    settings = _settings()
    assert guard.collect_violations(
        {"core/old_huge.py": 5000}, {"files": {}}, settings, bootstrapping=True,
    ) == []
    assert [v.code for v in guard.collect_violations(
        {"core/new_huge.py": 5000}, {"files": {}}, settings,
    )] == ["NEW_FILE_TOO_LARGE"]


def test_legacy_large_file_cannot_grow_but_can_shrink():
    settings = _settings()
    grew = guard.collect_violations({"core/example.py": 202}, _baseline(201), settings)
    assert [v.code for v in grew] == ["LEGACY_FILE_GREW"]
    shrunk = guard.collect_violations({"core/example.py": 150}, _baseline(201), settings)
    assert shrunk == []


def test_normal_file_growth_allowance_and_boundary():
    settings = _settings()
    assert guard.collect_violations({"core/example.py": 120}, _baseline(100), settings) == []
    violations = guard.collect_violations({"core/example.py": 121}, _baseline(100), settings)
    assert [v.code for v in violations] == ["FILE_GROWTH_EXCEEDED"]


def test_valid_exemption_suppresses_size_rule_and_expiry_fails():
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    yesterday = (date.today() - timedelta(days=1)).isoformat()
    entry = {"file": "core/new.py", "reason": "generated", "owner": "architecture", "expires": tomorrow}
    assert guard.validate_exemption(entry) is None
    assert guard.collect_violations(
        {"core/new.py": 9999}, {"files": {}}, _settings(), {"core/new.py": entry},
    ) == []
    expired = dict(entry, expires=yesterday)
    violations = guard.collect_violations(
        {"core/new.py": 9999}, {"files": {}}, _settings(), {"core/new.py": expired},
    )
    assert [v.code for v in violations] == ["EXEMPTION_INVALID"]


def test_missing_exemption_fields_are_rejected():
    assert "缺少字段" in guard.validate_exemption({"reason": "x"})


def test_cli_update_then_detects_growth(tmp_path):
    root = tmp_path / "project"
    (root / "core").mkdir(parents=True)
    source = root / "core" / "example.py"
    source.write_text("x = 1\n", encoding="utf-8")
    config = root / "code_quality.toml"
    config.write_text(
        "[file_size_guard]\nmax_new_lines=100\nlarge_file_threshold=200\n"
        "max_growth_lines=2\ntargets=['core']\nexclude_parts=[]\nexclude_globs=[]\n",
        encoding="utf-8",
    )
    baseline = root / "baseline.json"
    report = root / "report.json"
    exemptions = root / "exemptions.json"
    parser = guard.build_parser()
    args = parser.parse_args([
        "--root", str(root), "--config", str(config), "--baseline", str(baseline),
        "--report", str(report), "--exemptions", str(exemptions), "--update-baseline",
    ])
    assert guard.run(args) == 0
    source.write_text("\n".join(f"x_{i} = {i}" for i in range(6)) + "\n", encoding="utf-8")
    args = parser.parse_args([
        "--root", str(root), "--config", str(config), "--baseline", str(baseline),
        "--report", str(report), "--exemptions", str(exemptions),
    ])
    assert guard.run(args) == 1
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["ok"] is False
    assert data["violations"][0]["code"] == "FILE_GROWTH_EXCEEDED"


def test_root_level_glob_target_only_matches_top_level_files(tmp_path):
    (tmp_path / "core").mkdir()
    (tmp_path / "nested").mkdir()
    (tmp_path / "main.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "core" / "app.py").write_text("x = 1\n", encoding="utf-8")
    (tmp_path / "nested" / "ignored.py").write_text("x = 1\n", encoding="utf-8")

    files = guard.iter_source_files(tmp_path, _settings(targets=("*.py",)))
    assert list(files) == ["main.py"]


def test_update_baseline_cannot_legalize_existing_file_growth(tmp_path):
    root = tmp_path / "project"
    (root / "core").mkdir(parents=True)
    source = root / "core" / "example.py"
    source.write_text("\n".join(f"x_{i} = {i}" for i in range(5)) + "\n", encoding="utf-8")
    config = root / "code_quality.toml"
    config.write_text(
        "[file_size_guard]\nmax_new_lines=100\nlarge_file_threshold=200\n"
        "max_growth_lines=2\ntargets=['core']\nexclude_parts=[]\nexclude_globs=[]\n",
        encoding="utf-8",
    )
    baseline = root / "baseline.json"
    report = root / "report.json"
    exemptions = root / "exemptions.json"
    parser = guard.build_parser()
    common = [
        "--root", str(root), "--config", str(config), "--baseline", str(baseline),
        "--report", str(report), "--exemptions", str(exemptions),
    ]
    args = parser.parse_args([*common, "--update-baseline"])
    assert guard.run(args) == 0
    original = baseline.read_text(encoding="utf-8")
    source.write_text("\n".join(f"x_{i} = {i}" for i in range(20)) + "\n", encoding="utf-8")
    args = parser.parse_args([*common, "--update-baseline"])
    assert guard.run(args) == 1
    assert baseline.read_text(encoding="utf-8") == original


def test_merge_baseline_never_raises_existing_zero_point(tmp_path):
    source = tmp_path / "example.py"
    source.write_text("\n".join(f"x_{i} = {i}" for i in range(10)) + "\n", encoding="utf-8")
    old = {"files": {"example.py": {"lines": 5, "sha256": "old"}}}
    merged, preserved = guard.merge_baseline(old, {"example.py": source})
    assert preserved == ["example.py"]
    assert merged["files"]["example.py"]["lines"] == 5

    source.write_text("x = 1\n", encoding="utf-8")
    merged, preserved = guard.merge_baseline(old, {"example.py": source})
    assert preserved == []
    assert merged["files"]["example.py"]["lines"] == 1


def test_rename_sources_rejects_duplicate_normalized_new_path():
    ops = file_size_baseline_ops
    old_files = {
        "core/old_a.py": {"lines": 10, "sha256": "a"},
        "core/old_b.py": {"lines": 10, "sha256": "b"},
    }
    fresh_files = {"core/new.py": {"lines": 10, "sha256": "new"}}
    renames = {"core/new.py": "core/old_a.py", "core/./new.py": "core/old_b.py"}

    with pytest.raises(ValueError, match=r"新路径.*重复"):
        ops.rename_sources(renames, old_files, fresh_files)


def test_exempt_new_large_file_cannot_shed_origin_by_deleting_exemption():
    settings = _settings(max_new_lines=100)
    baseline = {"files": {"core/generated.py": {
        "lines": 500, "sha256": "x", "exempt_new": True,
    }}}
    violations = guard.collect_violations({"core/generated.py": 500}, baseline, settings)
    assert [v.code for v in violations] == ["EXEMPTION_REQUIRED"]


def test_regression_gate_wires_guard_and_project_baseline_is_green():
    gate = (ROOT / "tools" / "run_regression_gate.py").read_text(encoding="utf-8")
    assert "file_size_guard.py" in gate
    settings = guard.load_settings()
    assert "tests" in settings.targets
    assert "test_50w" in settings.targets
    assert "*.py" in settings.targets, "根目录入口脚本也必须纳入体积守卫"
    baseline = json.loads((ROOT / "code_fix_report" / "file_size_baseline.json").read_text(encoding="utf-8")) \
        if (ROOT / "code_fix_report" / "file_size_baseline.json").is_file() else {"files": {}}
    shard_dir = ROOT / "code_fix_report" / "file_size_baseline.d"
    if shard_dir.is_dir():
        _metadata, baseline["files"] = baseline_shard_store.load_shards(shard_dir)
    assert baseline["files"], "必须显式生成体积基线，不能空基线放行全部存量文件"
    assert "tests/test_file_size_guard.py" in baseline["files"]
    exemptions = json.loads((ROOT / "code_fix_report" / "file_size_exemptions.json").read_text(encoding="utf-8"))
    assert isinstance(exemptions["exemptions"], list)
