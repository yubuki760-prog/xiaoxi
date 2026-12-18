"""叙事层输入容错：角色字符串不得按字符取，空/坏场景不得中断整章设计。"""
from __future__ import annotations

from core.literary_narrative_layer_mixin import LiteraryNarrativeLayerMixin


class _Imagery:
    emotions = ["压抑"]
    name = "旧灯"


class _ImageryLibrary:
    def get_by_genre(self, _genre):
        return [_Imagery()]


class _Engine(LiteraryNarrativeLayerMixin):
    def __init__(self):
        self._imagery_library = _ImageryLibrary()


def test_character_string_is_treated_as_one_name():
    engine = _Engine()

    text = engine._infer_subtext("他推门", "林远", "悬疑")

    assert "林远" in text
    assert "林" not in text.replace("林远", "")


def test_none_characters_use_protagonist():
    engine = _Engine()
    assert "主角" in engine._infer_subtext("他推门", None, "都市")


def test_bad_scene_rows_are_skipped_without_dropping_valid_scene():
    from core.literary_depth_engine import LiteraryDepthEngine

    engine = LiteraryDepthEngine.__new__(LiteraryDepthEngine)
    engine._imagery_library = _ImageryLibrary()
    outline = {
        "genre": "悬疑",
        "scenes": [None, "bad", {"plot": "他推门", "setting": "旧屋", "characters": ["林远"]}],
    }

    layers = engine.design_narrative_layers(outline, theme="真相")

    assert len(layers) == 1
    assert "他推门" in layers[0].surface_layer


def test_non_dict_chapter_outline_returns_empty():
    from core.literary_depth_engine import LiteraryDepthEngine

    engine = LiteraryDepthEngine.__new__(LiteraryDepthEngine)
    assert engine.design_narrative_layers("not-a-dict") == []


def test_non_string_plot_and_setting_do_not_crash():
    engine = _Engine()
    layer = engine._create_single_narrative_layer(
        plot=None, setting=None, characters=[], genre="未知", theme="",
    )
    assert "补充表层情节" in layer.surface_layer
    assert "补充象征层" in layer.symbolic_layer
