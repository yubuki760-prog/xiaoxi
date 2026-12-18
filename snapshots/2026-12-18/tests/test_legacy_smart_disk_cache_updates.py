"""SmartDiskCache must observe file updates and replacement, not only directory mtime."""

from __future__ import annotations

import json
import os

from core.smart_disk_cache import SmartDiskCache


def _write_progress(path, chapter: int, *, mtime: float) -> None:
    path.write_text(json.dumps({"chapter": chapter}), encoding="utf-8")
    os.utime(path, (mtime, mtime))


def test_same_directory_mtime_still_detects_latest_file_update(tmp_path) -> None:
    progress = tmp_path / "progress.json"
    _write_progress(progress, 1, mtime=1000.0)
    cache = SmartDiskCache(str(tmp_path))
    assert cache.poll() == {"chapter": 1}

    dir_stat = tmp_path.stat()
    _write_progress(progress, 2, mtime=1001.0)
    os.utime(tmp_path, (dir_stat.st_atime, dir_stat.st_mtime))

    assert cache.poll() == {"chapter": 2}


def test_replacement_file_with_same_mtime_is_not_masked_by_old_file_cache(tmp_path) -> None:
    first = tmp_path / "a.json"
    second = tmp_path / "b.json"
    _write_progress(first, 1, mtime=1000.0)
    _write_progress(second, 2, mtime=999.0)
    cache = SmartDiskCache(str(tmp_path))
    assert cache.poll() == {"chapter": 1}

    first.unlink()
    _write_progress(second, 3, mtime=1000.0)

    assert cache.poll() == {"chapter": 3}


def test_same_path_recreated_with_same_mtime_is_reread(tmp_path) -> None:
    progress = tmp_path / "progress.json"
    _write_progress(progress, 1, mtime=1000.0)
    cache = SmartDiskCache(str(tmp_path))
    assert cache.poll() == {"chapter": 1}

    progress.unlink()
    _write_progress(progress, 2, mtime=1000.0)

    assert cache.poll() == {"chapter": 2}


def test_poll_count_reflects_every_poll_even_when_directory_is_empty(tmp_path) -> None:
    cache = SmartDiskCache(str(tmp_path))

    assert cache.poll() is None
    assert cache.poll() is None
    assert cache.stats["poll_count"] == 2


def test_unchanged_file_returns_no_change_without_reparse(tmp_path, monkeypatch) -> None:
    progress = tmp_path / "progress.json"
    _write_progress(progress, 1, mtime=1000.0)
    cache = SmartDiskCache(str(tmp_path))
    assert cache.poll() == {"chapter": 1}

    def fail_load(*args, **kwargs):
        message = "unchanged content should not be reparsed"
        raise AssertionError(message)

    monkeypatch.setattr("core.smart_disk_cache.json.loads", fail_load)
    assert cache.poll() is None


def test_invalid_json_does_not_replace_last_good_data_and_recovers(tmp_path) -> None:
    progress = tmp_path / "progress.json"
    _write_progress(progress, 1, mtime=1000.0)
    cache = SmartDiskCache(str(tmp_path))
    assert cache.poll() == {"chapter": 1}

    progress.write_text("{not-json", encoding="utf-8")
    assert cache.poll() is None

    _write_progress(progress, 2, mtime=1001.0)
    assert cache.poll() == {"chapter": 2}


def test_transient_read_failure_does_not_commit_file_signature(tmp_path, monkeypatch) -> None:
    progress = tmp_path / "progress.json"
    _write_progress(progress, 1, mtime=1000.0)
    cache = SmartDiskCache(str(tmp_path))
    assert cache.poll() == {"chapter": 1}

    _write_progress(progress, 2, mtime=1001.0)
    real_open = open
    failed = False

    def fail_once(*args, **kwargs):
        nonlocal failed
        if not failed and str(args[0]) == str(progress):
            failed = True
            message = "temporarily locked"
            raise PermissionError(message)
        return real_open(*args, **kwargs)

    monkeypatch.setattr("builtins.open", fail_once)
    assert cache.poll() is None
    assert cache.poll() == {"chapter": 2}
