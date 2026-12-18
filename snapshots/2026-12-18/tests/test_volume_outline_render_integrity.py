from __future__ import annotations

from core.outline_single_volume_mixin import OutlineSingleVolumeMixin


class _Renderer(OutlineSingleVolumeMixin):
    pass


def test_non_mapping_volume_is_skipped_without_losing_other_volumes():
    outline = {"title": "测试", "volumes": [None, "bad", {"vol": 2, "volume_name": "第二卷"}]}

    text = _Renderer()._render_volume_only_human_outline(outline)

    assert "第 2 卷：《第二卷》" in text


def test_none_tags_and_milestones_do_not_break_human_render():
    outline = {"volumes": [{"genre_tags": None, "key_milestones": None}]}

    text = _Renderer()._render_volume_only_human_outline(outline)

    assert "第 0 卷" in text
    assert "关键里程碑" not in text


def test_string_tags_are_not_rendered_character_by_character():
    outline = {"volumes": [{"vol": 1, "genre_tags": "悬疑,修仙", "key_milestones": "主角入局"}]}

    text = _Renderer()._render_volume_only_human_outline(outline)

    assert "题材标签：悬疑,修仙" in text
    assert "题材标签：悬, 疑, ,, 修, 仙" not in text
    assert "1. 主角入局" in text


def test_non_list_volumes_do_not_crash_and_scalar_fields_are_readable():
    outline = {
        "title": "测试",
        "total_chapters": None,
        "words_per_chapter": [],
        "volumes": "bad",
    }

    text = _Renderer()._render_volume_only_human_outline(outline)

    assert "《测试》 分卷大纲" in text
    assert "预计总章节数：0" in text
    assert "每章字数：约 2500 字" in text
