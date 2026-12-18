"""P306: spec ids must stay inside the store and corrupt numeric metadata must not crash."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from core.spec_persistence_manager import SpecPersistenceManager


@pytest.fixture
def manager(tmp_path: Path) -> SpecPersistenceManager:
    return SpecPersistenceManager(tmp_path)


def test_parent_path_spec_id_is_rejected(manager: SpecPersistenceManager) -> None:
    assert manager.load_spec("../outside") is None
    assert manager.delete_spec("..") is False
    assert manager.update_spec("../../outside", {"x": 1}) is False
    assert manager.confirm_spec("a/b") is False


def test_bad_shard_count_falls_back_to_single_file(manager: SpecPersistenceManager) -> None:
    folder = manager.spec_dir / "spec_bad_shard"
    folder.mkdir()
    (folder / "spec_data.json").write_text(json.dumps({"title": "ok"}), encoding="utf-8")

    data = manager._load_spec_data(folder, {"shard_count": "bad"})

    assert data == {"title": "ok"}


def test_bad_version_metadata_does_not_crash_update(manager: SpecPersistenceManager) -> None:
    spec_id = manager.save_spec({"title": "first"}, stage="extracted")
    meta_path = manager.spec_dir / spec_id / manager.META_FILE
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    meta["version"] = "bad"
    meta_path.write_text(json.dumps(meta), encoding="utf-8")

    assert manager.update_spec(spec_id, {"title": "second"}) is True
    loaded = manager.load_spec(spec_id)
    assert loaded is not None
    assert loaded["title"] == "second"


def test_non_mapping_meta_rows_skipped_in_lists(manager: SpecPersistenceManager) -> None:
    bad = manager.spec_dir / "spec_bad_meta"
    bad.mkdir()
    (bad / manager.META_FILE).write_text("[1,2,3]", encoding="utf-8")
    good_id = manager.save_spec({"title": "good"}, stage="extracted")

    pending = manager.list_pending_specs()

    assert good_id in {row["spec_id"] for row in pending}
    assert all(isinstance(row, dict) for row in pending)
