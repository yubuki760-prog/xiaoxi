"""深度传说片段必须容忍真实旧项目中的坏结构，且不丢失有效事实。"""

import json

from core.chapter_prompt_context_mixin import ChapterPromptContextMixin


class _Host(ChapterPromptContextMixin):
    project_id = "p1"

    def _log(self, msg, level="INFO"):
        del msg, level


def test_timeline_mapping_events_are_rendered(tmp_path):
    (tmp_path / "前史时间线.json").write_text(
        json.dumps({"events": [{"time": "旧历", "event": "城门封存"}]}),
        encoding="utf-8",
    )

    text = _Host()._ldlc_timeline_fragment(str(tmp_path))

    assert "前史时间线" in text
    assert "城门封存" in text


def test_timeline_skips_non_dict_entries_and_keeps_valid_event(tmp_path):
    (tmp_path / "前史时间线.json").write_text(
        json.dumps(["bad", {"time": "今夜", "event": "雨夜追凶"}]),
        encoding="utf-8",
    )

    text = _Host()._ldlc_timeline_fragment(str(tmp_path))

    assert "雨夜追凶" in text
    assert "bad" not in text


def test_none_main_character_does_not_crash_and_falls_back(tmp_path):
    char_dir = tmp_path / "角色卡"
    char_dir.mkdir()
    (char_dir / "角色卡_主角.json").write_text(
        json.dumps({"secret_layers": {"public_mask": "冷静"}}),
        encoding="utf-8",
    )

    text = _Host()._ldlc_char_fragment(str(tmp_path), {"main_character": None})

    assert "角色档案: 主角" in text
    assert "冷静" in text
