"""AC-7/8：体积/质量基线分片、定向更新、重复检测与棘轮保持。"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import pytest

from tools import quality_baseline_shards as quality

ROOT = Path(__file__).resolve().parent.parent


def _load(name, rel):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    assert spec
    assert spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


shards = _load("baseline_shard_store_test", "tools/baseline_shard_store.py")
size_guard = _load("file_size_guard_shard_test", "tools/file_size_guard.py")


def test_owner_mapping_and_duplicate_detection(tmp_path):
    assert shards.owner_for("core/a.py") == "core"
    assert shards.owner_for("tests/test_a.py") == "tests"
    assert shards.owner_for("tools/x.py") == "tools"
    assert shards.owner_for("root_script.py") == "root"
    assert shards.owner_for("ruff|core/a.py", "code_quality") == "ruff"
    directory = tmp_path / "parts"
    shards.write_shards(directory, {"core/a.py": {"lines": 1}, "tools/b.py": {"lines": 2}}, kind="file_size")
    metadata, entries = shards.load_shards(directory)
    assert metadata["schema_version"] == 2
    assert set(entries) == {"core/a.py", "tools/b.py"}
    core = json.loads((directory / "core.json").read_text(encoding="utf-8"))
    core["entries"]["tools/b.py"] = {"lines": 2}
    (directory / "core.json").write_text(json.dumps(core), encoding="utf-8")
    with pytest.raises(shards.ShardError, match="重复"):
        shards.load_shards(directory)


def test_migrate_legacy_preserves_entries_and_archives_once(tmp_path):
    legacy = tmp_path / "file_size_baseline.json"
    payload = {"schema_version": 1, "files": {"core/a.py": {"lines": 10, "sha256": "a"}}}
    legacy.write_text(json.dumps(payload), encoding="utf-8")
    archive = tmp_path / "archive"
    directory = tmp_path / "parts"
    written = shards.migrate_legacy(legacy, directory, kind="file_size", archive_dir=archive)
    assert len(written) == 1
    _, entries = shards.load_shards(directory)
    assert entries == payload["files"]
    assert not legacy.exists()
    assert list(archive.glob("*.pre_shard_20261207"))
    with pytest.raises(shards.ShardError):
        shards.migrate_legacy(legacy, directory, kind="file_size", archive_dir=archive)


def test_size_merge_preserves_growth_zero_point_and_only_selected_shard(tmp_path):
    old = {"files": {"core/a.py": {"lines": 100, "sha256": "old"}}}
    files = {"core/a.py": tmp_path / "a.py"}
    files["core/a.py"].write_text("\n" * 120, encoding="utf-8")
    merged, preserved = size_guard.merge_baseline(old, files)
    assert preserved == ["core/a.py"]
    assert merged["files"]["core/a.py"]["lines"] == 100
    assert merged["files"]["core/a.py"]["sha256"] != "old"


def test_corrupt_or_unsupported_shard_fails_closed(tmp_path):
    directory = tmp_path / "parts"
    directory.mkdir()
    (directory / "core.json").write_text("{bad", encoding="utf-8")
    with pytest.raises(shards.ShardError, match="损坏"):
        shards.load_shards(directory)


def test_targeted_update_reloads_inside_lock_and_preserves_other_owners(tmp_path):
    directory = tmp_path / "parts"
    shards.write_shards(directory, {
        "core/a.py": {"lines": 10}, "core/b.py": {"lines": 20},
        "tools/c.py": {"lines": 30},
    }, kind="file_size")
    shards.update_shards(
        directory, {"core/a.py": {"lines": 11}, "core/b.py": None},
        kind="file_size", lock_root=tmp_path,
    )
    _, entries = shards.load_shards(directory)
    assert entries == {"core/a.py": {"lines": 11}, "tools/c.py": {"lines": 30}}


def test_quality_group_update_merges_instead_of_wiping_other_tools(tmp_path):
    legacy = tmp_path / "code_quality_baseline.json"
    directory = tmp_path / "code_quality_baseline.d"
    quality.save_quality_baseline(legacy, directory, {
        "ruff|a.py|E1": 1, "bandit|b.py|B1": 2,
    })
    regressions, initialized = quality.apply_baseline(
        update=True, check=False, groups=["static"], baseline_mode=False,
        tools_run=["ruff"], current={"ruff|a.py|E1": 3},
        path=legacy, directory=directory,
    )
    assert regressions == []
    assert initialized is False
    assert quality.load_quality_baseline(legacy, directory) == {
        "ruff|a.py|E1": 3, "bandit|b.py|B1": 2,
    }


def test_sharded_quality_baseline_rejects_non_integer_counts(tmp_path):
    legacy = tmp_path / "code_quality_baseline.json"
    directory = tmp_path / "code_quality_baseline.d"
    shards.write_shards(directory, {
        "ruff|a.py|E1": "3", "bandit|b.py|B1": True,
    }, kind="code_quality")

    with pytest.raises(ValueError, match="质量基线格式非法"):
        quality.load_quality_baseline(legacy, directory)


def test_explicit_legacy_baseline_isolated_from_default_shard_dir(tmp_path):
    legacy = tmp_path / "custom" / "file_size_baseline.json"
    shard_dir = size_guard._resolve_baseline_dir(legacy, None)
    assert shard_dir == legacy.parent / "file_size_baseline.d"
    assert shard_dir != size_guard.DEFAULT_BASELINE_DIR.resolve()
    explicit = tmp_path / "explicit.d"
    assert size_guard._resolve_baseline_dir(legacy, str(explicit)) == explicit.resolve()


def test_migrate_update_export_and_rollback_roundtrip(tmp_path):
    original = tmp_path / "file_size_baseline.json"
    original.write_text(json.dumps({"files": {"core/a.py": {"lines": 10}}}), encoding="utf-8")
    directory = tmp_path / "parts"
    archive = tmp_path / "archive"
    shards.migrate_legacy(original, directory, kind="file_size", archive_dir=archive)
    shards.update_shards(
        directory, {"tools/new.py": {"lines": 5}, "core/a.py": {"lines": 9}},
        kind="file_size", lock_root=tmp_path,
    )
    rollback = tmp_path / "rollback" / "file_size_baseline.json"
    shards.export_legacy(directory, rollback, kind="file_size", lock_root=tmp_path)
    exported = json.loads(rollback.read_text(encoding="utf-8"))
    assert exported["files"] == {
        "core/a.py": {"lines": 9}, "tools/new.py": {"lines": 5},
    }
    restored_dir = tmp_path / "restored"
    shards.migrate_legacy(rollback, restored_dir, kind="file_size", archive_dir=archive)
    _, restored = shards.load_shards(restored_dir)
    assert restored == exported["files"]
    assert directory.exists()
    assert list(archive.glob("*.pre_shard_20261207"))
