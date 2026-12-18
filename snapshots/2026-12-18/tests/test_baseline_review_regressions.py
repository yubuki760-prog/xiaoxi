"""独立复核追加的体积 rename、路径规范化与质量基线故障关闭用例。"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOLS = ROOT / "tools"
if str(TOOLS) not in sys.path:
    sys.path.insert(0, str(TOOLS))


def _load_size_guard():
    spec = importlib.util.spec_from_file_location(
        "file_size_guard_review_split", TOOLS / "file_size_guard.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


guard = _load_size_guard()


def test_explicit_rename_inherits_zero_point_and_undeclared_copy_move_is_rejected(tmp_path):
    source = tmp_path / "moved.py"
    source.write_text("\n" * 230, encoding="utf-8")
    digest = guard.file_hash(source)
    old = {"files": {"core/old.py": {"lines": 100, "sha256": digest}}}
    files = {"core/new.py": source}
    with pytest.raises(ValueError, match="rename"):
        guard.merge_baseline(old, files)
    merged, _ = guard.merge_baseline(old, files, renames={"core/new.py": "core/old.py"})
    entry = merged["files"]["core/new.py"]
    assert entry["lines"] == 100
    assert entry["renamed_from"] == "core/old.py"
    assert "core/old.py" not in merged["files"]


def test_selected_paths_normalize_and_reject_escape_or_unknown(tmp_path):
    known = {"core/a.py", "tests/test_b.py"}
    assert guard.normalize_selected_paths([".\\CORE\\a.py", "tests/./test_b.py"], known) == {
        "core/a.py", "tests/test_b.py",
    }
    with pytest.raises(ValueError, match="逃逸|绝对"):
        guard.normalize_selected_paths(["../outside.py"], known)
    with pytest.raises(ValueError, match="绝对"):
        guard.normalize_selected_paths([str(tmp_path / "absolute.py")], known)
    with pytest.raises(ValueError, match="不在当前源码"):
        guard.normalize_selected_paths(["core/typo.py"], known)


def test_explicit_missing_scan_target_fails_before_running_tools(monkeypatch):
    import code_quality_scan as scan

    def _unexpected_scan(*_args, **_kwargs):
        raise AssertionError("缺失目标不得进入扫描或基线比较")

    monkeypatch.setattr(scan, "_run_scan_pass", _unexpected_scan)
    exit_code = scan.main(["--targets", "core/typo_intent_state.py", "--quiet"])
    assert exit_code == 2


def test_failed_quality_tool_does_not_clear_its_baseline_prefix(tmp_path):
    import quality_baseline_shards as quality

    legacy = tmp_path / "quality.json"
    directory = tmp_path / "parts"
    quality.save_quality_baseline(legacy, directory, {
        "ruff|a.py|E1": 4, "bandit|b.py|B1": 2,
    })
    with pytest.raises(ValueError, match="成功"):
        quality.apply_baseline(
            update=True, check=False, groups=["static"], baseline_mode=False,
            tools_run=["ruff", "bandit"], successful_tools={"bandit"},
            current={"bandit|b.py|B1": 2}, path=legacy, directory=directory,
        )
    assert quality.load_quality_baseline(legacy, directory)["ruff|a.py|E1"] == 4


def test_rename_requires_old_removed_and_new_unregistered(tmp_path):
    old_source = tmp_path / "old.py"
    new_source = tmp_path / "new.py"
    old_source.write_text("old\n", encoding="utf-8")
    new_source.write_text("new\n", encoding="utf-8")
    old = {"files": {"core/old.py": {"lines": 1, "sha256": "old"}}}
    with pytest.raises(ValueError, match="旧路径必须已消失"):
        guard.merge_baseline(
            old, {"core/old.py": old_source, "core/new.py": new_source},
            renames={"core/new.py": "core/old.py"},
        )
    with pytest.raises(ValueError, match="新路径已登记"):
        guard.merge_baseline(
            {"files": {**old["files"], "core/new.py": {"lines": 1, "sha256": "new"}}},
            {"core/new.py": new_source}, renames={"core/new.py": "core/old.py"},
        )


def test_cli_rename_preparation_does_not_mark_new_path_as_preexisting(tmp_path):
    old_files = {"core/old.py": {"lines": 10, "sha256": "old"}}
    files = {"core/new.py": tmp_path / "new.py"}
    files["core/new.py"].write_text("new\n", encoding="utf-8")
    baseline = {"schema_version": 1, "files": dict(old_files)}
    args = type("Args", (), {"rename": ["core/new.py=core/old.py"]})()
    exit_code = guard._apply_rename_baseline(args, old_files, files, baseline)
    assert exit_code is None
    merged, _ = guard.merge_baseline(
        {"schema_version": 1, "files": old_files}, files,
        renames={"core/new.py": "core/old.py"},
    )
    assert merged["files"]["core/new.py"]["renamed_from"] == "core/old.py"


def test_partial_paths_do_not_remove_unselected_rename_old_path():
    changes = guard._selected_changes(
        {"core/new_a.py"}, {"core/new_a.py": {"lines": 10}}, {"core/old_a.py"},
    )
    assert changes == {"core/new_a.py": {"lines": 10}, "core/old_a.py": None}


class _FailedToolProcess:
    returncode = 2
    stdout = ""
    stderr = "internal failure without diagnostics"


def test_mypy_nonzero_without_records_is_not_success(monkeypatch):
    import code_quality_scan as scan

    monkeypatch.setattr(scan, "_run", lambda *args, **kwargs: _FailedToolProcess())
    result = scan.run_mypy({"scan": {"max_items": 100}, "tools": {"mypy": {}}}, ["core/a.py"])
    assert result["available"] is False
    assert result.get("error")


def test_ty_nonzero_without_records_is_not_success(monkeypatch):
    import code_quality_scan as scan

    monkeypatch.setattr(scan, "_script_exe", lambda _name: "ty")
    monkeypatch.setattr(scan, "_run", lambda *args, **kwargs: _FailedToolProcess())
    result = scan.run_ty({"scan": {"max_items": 100}, "tools": {"ty": {}}}, ["core/a.py"])
    assert result["available"] is False
    assert result.get("error")


def test_pyrefly_nonzero_without_records_is_not_success(monkeypatch):
    import code_quality_scan as scan

    monkeypatch.setattr(scan, "_script_exe", lambda _name: "pyrefly")
    monkeypatch.setattr(scan, "_run", lambda *args, **kwargs: _FailedToolProcess())
    result = scan.run_pyrefly({"scan": {"max_items": 100}, "tools": {"pyrefly": {}}}, ["core/a.py"])
    assert result["available"] is False
    assert result.get("error")


def test_corrupt_legacy_quality_baseline_is_not_replaced_by_empty(tmp_path):
    import quality_baseline_shards as quality

    legacy = tmp_path / "quality.json"
    legacy.write_text("{broken", encoding="utf-8")
    with pytest.raises(ValueError):
        quality.merge_gate_baseline(legacy, tmp_path / "parts", ["ruff"], {"ruff|a|E": 1})
    assert legacy.read_text(encoding="utf-8") == "{broken"
    assert not (tmp_path / "parts").exists()
