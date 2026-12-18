"""清理中心的数据保留边界与路径安全。"""
from __future__ import annotations

import os
import sys

import pytest

from core.cleanup_center import CleanupCenter


def _touch(path, content="{}", mtime=None):
    path.write_text(content, encoding="utf-8")
    if mtime is not None:
        os.utime(path, (mtime, mtime))


def test_normal_cache_is_still_cleanable(tmp_path):
    cache = tmp_path / "logs" / "__pycache__"
    cache.mkdir(parents=True)
    compiled = cache / "sample.pyc"
    _touch(compiled)
    center = CleanupCenter(tmp_path)

    assert center._is_safe_candidate(cache) is True
    result = center.execute("basic")
    assert result["deleted_count"] >= 1
    assert not cache.exists()


def test_stock_ranking_and_prediction_keep_latest_per_family(tmp_path):
    logs = tmp_path / "logs"
    logs.mkdir()
    ranking_old = logs / "all_a_share_20260101.json"
    ranking_new = logs / "all_a_share_20260102.json"
    prediction_old = logs / "stock_prediction_20260101.jsonl"
    prediction_new = logs / "stock_prediction_20260102.jsonl"
    for path, stamp in (
        (ranking_old, 100), (ranking_new, 300),
        (prediction_old, 200), (prediction_new, 400),
    ):
        _touch(path, mtime=stamp)
    center = CleanupCenter(tmp_path)

    candidates = set(center._find_old_stock_data())

    assert candidates == {ranking_old, prediction_old}
    assert ranking_new.exists()
    assert prediction_new.exists()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows junction contract")
def test_junction_to_protected_directory_is_not_deleted(tmp_path):
    import _winapi

    logs = tmp_path / "logs"
    logs.mkdir()
    protected_dir = tmp_path / "backup_files"
    protected_dir.mkdir()
    protected = protected_dir / "keep.txt"
    _touch(protected, "keep")
    junction = logs / "linked_backup"
    _winapi.CreateJunction(str(protected_dir), str(junction))

    center = CleanupCenter(tmp_path)
    assert center._is_safe_candidate(junction) is False
    result = center.execute("logs")
    assert result["failed_count"] == 0
    assert protected.read_text(encoding="utf-8") == "keep"
    assert protected_dir.exists()
