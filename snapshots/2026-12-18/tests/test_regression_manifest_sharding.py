"""manifest/R5 分片：schema、所有权、定向更新和故障关闭。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load(name, rel):
    tools_dir = str(ROOT / "tools")
    if tools_dir not in sys.path:
        sys.path.insert(0, tools_dir)
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


manifests = _load("regression_manifest_store_test", "tools/regression_manifest_store.py")


def _group(**overrides):
    payload = {
        "schema_version": 2, "group": "unit-test", "name": "单元",
        "purpose": "测试分片", "timeout_seconds": 60,
        "tests": ["tests/test_a.py"], "pytest_args": ["--tb=short"],
    }
    payload.update(overrides)
    return payload


def test_manifest_validation_and_duplicate_ownership(tmp_path):
    directory = tmp_path / "manifests"
    directory.mkdir()
    (directory / "a.json").write_text(json.dumps(_group()), encoding="utf-8")
    (directory / "b.json").write_text(json.dumps(_group(
        group="other", owned_tests=[], allow_repeated_tests=True,
    )), encoding="utf-8")
    groups = manifests.load_manifests(directory)
    assert len(groups) == 2
    groups[1]["owned_tests"] = ["tests/test_a.py"]
    groups[1]["group"] = "other"
    (directory / "b.json").write_text(json.dumps(groups[1]), encoding="utf-8")
    groups = manifests.load_manifests(directory)
    with pytest.raises(manifests.ManifestError, match="重复归属"):
        manifests.collect_test_assets(groups)


def _load_and_collect(directory):
    groups = manifests.load_manifests(directory)
    return manifests.collect_test_assets(groups)


@pytest.mark.parametrize(("field", "value"), [
    ("schema_version", 1), ("group", "BAD GROUP"), ("tests", []),
    ("timeout_seconds", 0), ("timeout_seconds", True), ("purpose", ""),
    ("tests", ["../escape.py"]),
    ("tests", ["tests/../outside.py"]), ("tests", ["C:/absolute/test_x.py"]),
    ("tests", ["tests\\test_a.py"]),
])
def test_invalid_manifest_fails_closed(tmp_path, field, value):
    directory = tmp_path / "manifests"
    directory.mkdir()
    payload = _group(**{field: value})
    (directory / "bad.json").write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(manifests.ManifestError):
        _load_and_collect(directory)


def test_duplicate_tests_inside_group_are_rejected(tmp_path):
    directory = tmp_path / "manifests"
    directory.mkdir()
    payload = _group(tests=["tests/test_a.py", "tests/test_a.py"])
    (directory / "a.json").write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(manifests.ManifestError, match="重复"):
        manifests.load_manifests(directory)


def test_every_manifest_group_is_executed_exactly_once_by_gate(tmp_path):
    gate = _load("regression_gate_manifest_wiring_test", "tools/run_regression_gate.py")
    directory = tmp_path / "manifests"
    directory.mkdir()
    payload = _group(group="53-concurrency-governance")
    (directory / "53.json").write_text(json.dumps(payload), encoding="utf-8")
    check = gate.GateCheck(name="单元", command=["python"], purpose="测试",
                           group_id="53-concurrency-governance")
    assert gate.validate_manifest_wiring([check], directory) == []
    (directory / "new-group.json").write_text(
        json.dumps(_group(group="54-new-group", name="新组")), encoding="utf-8",
    )
    with pytest.raises(RuntimeError, match="54-new-group"):
        gate.validate_manifest_wiring([check], directory)
    duplicate = [check, check]
    with pytest.raises(RuntimeError, match="重复执行"):
        gate.validate_manifest_wiring(duplicate, directory)


def test_command_rebuilds_original_pytest_order():
    group = _group(tests=["tests/test_b.py", "tests/test_a.py"], pytest_args=["-q"])
    assert manifests.command_for(group, "python") == [
        "python", "-m", "pytest", "tests/test_b.py", "tests/test_a.py", "-q",
    ]


def test_real_manifest_parity_index_has_no_missing_files():
    groups = manifests.load_manifests(ROOT / "tests/regression_manifests")
    ownership = manifests.collect_test_assets(groups)
    assert ownership
    for test in ownership:
        assert (ROOT / test).is_file(), test


def test_fingerprint_targeted_update_preserves_live_unselected_and_removes_deleted(tmp_path):
    store = _load("regression_fingerprint_store_test", "tools/regression_fingerprint_store.py")
    directory = tmp_path / "fingerprints"
    directory.mkdir()
    path = directory / "subdir.json"
    path.write_text(json.dumps({"schema_version": 2, "fingerprints": {
        "tests/subdir/test_a.py": {"md5": "old-a"},
        "tests/subdir/test_b.py": {"md5": "old-b"},
        "tests/subdir/deleted.py": {"md5": "old-deleted"},
    }}), encoding="utf-8")
    payload = {"fingerprints": {
        "tests/subdir/test_a.py": {"md5": "new-a"},
        "tests/subdir/test_b.py": {"md5": "current-b"},
    }}
    store.save_shards(payload, directory, tmp_path, {"tests/subdir/test_a.py"})
    merged = json.loads(path.read_text(encoding="utf-8"))["fingerprints"]
    assert merged == {
        "tests/subdir/test_a.py": {"md5": "new-a"},
        "tests/subdir/test_b.py": {"md5": "old-b"},
        "tests/subdir/deleted.py": {"md5": "old-deleted"},
    }
    store.save_shards(
        payload, directory, tmp_path,
        {"tests/subdir/test_a.py", "tests/subdir/deleted.py"}, confirm_deletions=True,
    )
    merged = json.loads(path.read_text(encoding="utf-8"))["fingerprints"]
    assert "tests/subdir/deleted.py" not in merged


def test_contract_engine_real_cli_loads_flat_tool_dependencies():
    import subprocess

    result = subprocess.run(
        [sys.executable, str(ROOT / "core" / "regression_asset_contract_engine.py"), "--help"],
        capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode == 0, result.stderr
    assert "--update-baseline" in result.stdout
