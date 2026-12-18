"""P329: revision history config and malformed chapter rows must not abort planning."""

from __future__ import annotations

from core import config
from core.novel_revision_manager import NovelRevisionManager


def test_bad_history_limit_uses_default(monkeypatch):
    manager = NovelRevisionManager()
    monkeypatch.setattr(config, "SETTING_EXTRACTION_HISTORY_LIMIT", "bad", raising=False)

    history = manager._history_context([{"role": "user", "content": "修改设定"}])

    assert history == [{"role": "user", "content": "修改设定"}]


def test_history_non_string_role_is_normalized(monkeypatch):
    manager = NovelRevisionManager()
    monkeypatch.setattr(config, "SETTING_EXTRACTION_HISTORY_LIMIT", 80, raising=False)

    history = manager._history_context([{"role": 7, "content": "内容"}, {"content": ["bad"]}])

    assert history[0]["role"] == "7"
    assert history[1]["content"] == "['bad']"


def test_volume_scope_skips_bad_rows_and_bad_volume_numbers():
    chapters = [
        None,
        "bad",
        {"chapter_num": "bad", "volume_num": "2"},
        {"chapter_num": 4, "volume_num": "2"},
        {"chapter_num": 5, "volume_num": 3},
    ]

    scope = NovelRevisionManager._explicit_volume_scope(chapters, "修改第2卷")

    assert scope is not None
    assert scope["indexes"] == [2, 3]
    assert scope["chapter_nums"] == [3, 4]


def test_plan_outline_revision_non_mapping_outline():
    manager = NovelRevisionManager()

    scope = manager._plan_outline_revision(None, "修改第1章")

    assert scope["kind"] == "master"
