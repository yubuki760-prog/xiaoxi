"""真实边界回归：剧情主线分类可用，叙事前序约束始终有默认值。"""

from __future__ import annotations

from types import SimpleNamespace

from core.intelligent_context_analyzer import (
    NARRATIVE_PHASES,
    IntelligentContextAnalyzer,
    SemanticProfile,
)
from core.quality_assurance_pipeline import QualityAssurancePipeline
from core.setting_evolution_engine import SettingCategory


class _EvolutionStub:
    def __init__(self):
        self._settings = {}


def test_plot_category_exists_and_round_trips():
    assert SettingCategory.PLOT.value == "plot"
    assert SettingCategory.from_string("PLOT") is SettingCategory.PLOT
    assert SettingCategory("plot") is SettingCategory.PLOT


def test_init_evo_from_cards_accepts_plot_without_attribute_error():
    pipeline = object.__new__(QualityAssurancePipeline)
    evo = _EvolutionStub()
    cards = [{"name": "主线", "category": "剧情主线", "content": "贯穿全书的冲突"}]

    pipeline._init_evo_from_cards(evo, "task-1", cards)

    settings = evo._settings["task-1"]
    assert len(settings) == 1
    assert next(iter(settings.values())).category is SettingCategory.PLOT


def test_infer_phase_with_previous_profile_and_no_marker_is_valid():
    analyzer = object.__new__(IntelligentContextAnalyzer)
    analyzer.feature_extractor = SimpleNamespace(PHASE_MARKERS={})
    previous = [SemanticProfile(narrative_phase="unknown", tension_level=0.5)]

    phase = analyzer._infer_narrative_phase(1, 10, [], previous)

    assert phase in NARRATIVE_PHASES
