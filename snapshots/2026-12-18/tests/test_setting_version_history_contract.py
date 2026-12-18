"""设定版本按章回查与重启恢复不得取错快照或改ID。"""
from __future__ import annotations

from core.setting_version_tracker import (
    ChangeType,
    SettingVersionTracker,
)


def _tracker(tmp_path):
    tracker = SettingVersionTracker.__new__(SettingVersionTracker)
    from pathlib import Path
    import threading

    tracker._data_dir = Path(tmp_path)
    tracker._evolutions = {}
    tracker._chapter_index = {}
    tracker._version_index = {}
    tracker._lock = threading.RLock()
    tracker._config = {
        "auto_save": True,
        "max_versions_per_setting": 500,
        "stability_window_size": 10,
        "unstable_threshold": 0.5,
        "cleanup_suggestion_threshold": 100,
        "auto_infer_severity": True,
    }
    tracker._event_subscriptions = []
    return tracker


def _record(tracker, setting_id, chapter, value):
    return tracker.record_version(
        setting_id,
        {"value": value},
        chapter,
        ChangeType.MODIFIED,
        f"chapter {chapter}: {value}",
        setting_name="测试设定",
    )


def test_chapter_lookup_uses_maximum_eligible_chapter_not_insertion_order(tmp_path):
    tracker = _tracker(tmp_path)
    _record(tracker, "s1", 10, "ten")
    _record(tracker, "s1", 5, "five-late")
    _record(tracker, "s1", 8, "eight-late")

    at7 = tracker.get_setting_content_at_chapter("s1", 7)
    at9 = tracker.get_setting_content_at_chapter("s1", 9)
    at20 = tracker.get_setting_content_at_chapter("s1", 20)

    assert at7 == {"value": "five-late"}
    assert at9 == {"value": "eight-late"}
    assert at20 == {"value": "ten"}


def test_latest_remains_last_record_even_with_late_chapter(tmp_path):
    tracker = _tracker(tmp_path)
    first = _record(tracker, "s1", 10, "ten")
    late = _record(tracker, "s1", 5, "late")

    assert tracker.get_latest_version("s1").version_id == late.version_id
    assert first.chapter_num == 10


def test_reload_preserves_original_setting_id_with_punctuation(tmp_path):
    tracker = _tracker(tmp_path)
    setting_id = "project:book-1/character.林越"
    created = _record(tracker, setting_id, 1, "initial")

    reloaded = _tracker(tmp_path)
    reloaded._load_all()

    assert setting_id in reloaded._evolutions
    assert created.version_id in reloaded._version_index
    assert reloaded.get_latest_version(setting_id).content == {"value": "initial"}


def test_same_sanitized_filename_collision_does_not_overwrite(tmp_path):
    tracker = _tracker(tmp_path)
    first_id = "a:b"
    second_id = "a/b"
    _record(tracker, first_id, 1, "first")
    _record(tracker, second_id, 1, "second")

    assert len(list(tmp_path.glob("*.json"))) == 2


def test_legacy_unhashed_file_still_loads_and_new_save_uses_hashed_path(tmp_path):
    tracker = _tracker(tmp_path)
    setting_id = "legacy:id"
    version = _record(tracker, setting_id, 1, "old")
    legacy = tmp_path / "legacy_id.json"
    old_path = tracker._setting_file_path(setting_id)
    old_path.rename(legacy)

    reloaded = _tracker(tmp_path)
    reloaded._load_all()
    assert reloaded.get_latest_version(setting_id).version_id == version.version_id

    reloaded._auto_save(setting_id)
    assert reloaded._setting_file_path(setting_id).exists()
