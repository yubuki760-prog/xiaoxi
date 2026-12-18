"""题材资料库混合识别不得重复融合同一范式。"""
from __future__ import annotations

from core.genre_narrative_paradigm import GenreParadigmRegistry
from core.genre_narrative_types import GenreNarrativeParadigm


def _paradigm(genre, pleasure):
    return GenreNarrativeParadigm(
        genre=genre, display_name=genre, core_pleasure=pleasure,
        core_question="q", emotional_arc="e", narrative_arc="n",
        volume_structure="v", chapter_function_distribution={}, pacing_pattern="p",
        setting_dimensions=[], extraction_focus="f", special_elements=[],
        outline_structure={}, volume_outline_fields=[], chapter_outline_fields=[],
        chapter_prompt_prefix=f"标题\n{genre}铁律", chapter_end_hook_type="h",
        chapter_start_hook_type="h", satisfaction_cycle="s", character_arc="c",
        protagonist_type="p", antagonist_type="a", relationship_dynamics="r",
        quality_metrics={}, forbidden_elements=[], must_have_elements=[],
    )


class _Registry(GenreParadigmRegistry):
    def __init__(self):
        self._paradigms = {
            "玄幻修仙": _paradigm("玄幻修仙", "成长"),
            "悬疑推理": _paradigm("悬疑推理", "解谜"),
        }


def test_same_genre_synonyms_do_not_trigger_fusion(tmp_path, monkeypatch):
    monkeypatch.setattr(GenreParadigmRegistry, "_CACHE_DIR", tmp_path)
    registry = _Registry()
    fused = []
    monkeypatch.setattr(registry, "_fuse_paradigms", lambda names, genre: fused.append(names))

    result = registry.get_paradigm("修仙仙侠")

    assert result is registry._paradigms["玄幻修仙"]
    assert fused == []


def test_non_string_genre_returns_none(tmp_path, monkeypatch):
    monkeypatch.setattr(GenreParadigmRegistry, "_CACHE_DIR", tmp_path)
    registry = _Registry()

    assert registry.get_paradigm(123) is None
    assert registry.get_paradigm(None) is None


def test_mixed_genre_primary_order_is_stable(tmp_path, monkeypatch):
    monkeypatch.setattr(GenreParadigmRegistry, "_CACHE_DIR", tmp_path)
    registry = _Registry()
    seen = []
    original = registry._fuse_paradigms

    def capture(names, genre):
        seen.append(list(names))
        return original(names, genre)

    monkeypatch.setattr(registry, "_fuse_paradigms", capture)
    registry.get_paradigm("悬疑修仙")

    assert seen == [["悬疑推理", "玄幻修仙"]]
