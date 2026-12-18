"""P353：持久化订阅注册表不接受无效项目路径，也不影响其他项目订阅。"""

import json

import pytest

from core import chapter_persistence_subscriber as facade


def test_register_invalid_path_raises_value_error_without_touching_registry():
    before = dict(facade._subscribers)
    with pytest.raises(ValueError, match="项目路径"):
        facade.register(None, None)
    with pytest.raises(ValueError, match="项目路径"):
        facade.register(None, "")
    assert facade._subscribers == before


def test_deactivate_invalid_path_returns_false():
    assert facade.deactivate_project(None) is False
    assert facade.deactivate_project("") is False


def test_score_records_bad_rows_do_not_abort_update_or_overview(tmp_path):
    from core.chapter_persistence_service import _rebuild_overview, _update_score_records

    notes = tmp_path / "notes"
    notes.mkdir()
    (notes / "评分记录.json").write_text(
        json.dumps([None, "bad", {"chapter_num": 1, "title": "旧"}, {"chapter_num": 2}]),
        encoding="utf-8",
    )
    records = _update_score_records(str(notes), 1, "新章", {"score": 80}, [])
    assert all(isinstance(row, dict) for row in records)
    _rebuild_overview(str(notes), records)
    assert (notes / "批注总览.md").is_file()


def test_event_data_from_non_mapping_payload_returns_empty_dict():
    from core.chapter_persistence_service import ChapterPersistenceSubscriber

    class Event:
        data = None

    assert ChapterPersistenceSubscriber._event_data_from_args((Event(),), {}) == {}
    assert ChapterPersistenceSubscriber._event_data_from_args((), {"event": None}) == {}


def test_replay_invalid_path_returns_false(monkeypatch):
    called = []
    monkeypatch.setattr(facade, "_replay", lambda path: called.append(path) or True)
    assert facade.replay_dirty_compensations(None) is False
    assert called == []
