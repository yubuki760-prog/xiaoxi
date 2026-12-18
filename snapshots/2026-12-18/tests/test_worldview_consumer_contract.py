"""世界观叙事约束与冲突/战力结构必须显式区分，禁止属性缺失后静默退回硬编码。"""
from types import SimpleNamespace

from core.dynamic_worldview_engine import DynamicWorldviewEngine
from core.quality_ai_consistency_mixin import QualityAIConsistencyMixin
from core.reasoning_engine import detect_worldview_cross_conflict


def _freeze_genre(monkeypatch, *, power_system: bool):
    class _Awareness:
        def normalize(self, genre):
            return genre

        def get_property(self, normalized, name):
            return power_system if name == "power_system" else None

    monkeypatch.setattr(
        "core.genre_awareness.GenreAwareness.get_instance",
        classmethod(lambda cls: _Awareness()),
    )


def test_current_narrative_only_result_exposes_empty_optional_structures():
    fusion = DynamicWorldviewEngine().infer_worldview({
        "genre": "悬疑", "world_type": "近未来都市；能力必须有边界和代价",
    })
    assert any("边界和代价" in item for item in fusion.narrative_constraints)
    assert fusion.conflict_resolutions == []
    assert fusion.fusion_rules == []
    assert fusion.components == []
    assert fusion.structure_status == "narrative_only"


def test_narrative_constraints_are_not_treated_as_conflict_rules(monkeypatch):
    fusion = SimpleNamespace(
        narrative_constraints=["不得回避冲突，必须让线索前后呼应"],
        conflict_resolutions=[], fusion_rules=[], components=[],
        structure_status="narrative_only",
    )
    monkeypatch.setattr(
        "core.dynamic_worldview_engine.get_dynamic_worldview_engine",
        lambda log_callback=None: SimpleNamespace(infer_worldview=lambda spec: fusion),
    )
    existing = {"name": "设定A", "content": "死者已经下葬"}
    new = {"name": "设定B", "content": "角色继续调查"}
    assert detect_worldview_cross_conflict(existing, new) is False


def test_legacy_conflict_resolution_mapping_is_consumed_without_attribute_error(monkeypatch):
    fusion = SimpleNamespace(conflict_resolutions=[{"conflict": "死亡 复活"}])
    monkeypatch.setattr(
        "core.dynamic_worldview_engine.get_dynamic_worldview_engine",
        lambda log_callback=None: SimpleNamespace(infer_worldview=lambda spec: fusion),
    )
    existing = {"name": "死亡", "content": "死亡"}
    new = {"name": "复活", "content": "复活"}
    assert detect_worldview_cross_conflict(existing, new) is True


def test_legacy_component_conflict_is_still_detected():
    from types import SimpleNamespace as NS

    from core.worldview_contract import reports_incompatible

    fusion = NS(fusion_rules=[], components=[
        NS(name="修仙", conflicts_with=["科技"], category="power_system", derived_rules=[]),
        NS(name="科技", conflicts_with=[], category="technology", derived_rules=[]),
    ])
    assert reports_incompatible(fusion) is True


def test_power_check_uses_explicit_power_narrative_without_legacy_components(monkeypatch):
    _freeze_genre(monkeypatch, power_system=False)
    obj = object.__new__(QualityAIConsistencyMixin)
    obj.current_genre = "近未来都市悬疑"
    obj._get_cached_worldview_fusion = lambda: SimpleNamespace(
        narrative_constraints=["异常感知能力必须有明确边界和累积代价"],
        components=[], structure_status="narrative_only",
    )
    assert obj._needs_power_level_check() is True


def test_non_power_narrative_does_not_force_power_check(monkeypatch):
    _freeze_genre(monkeypatch, power_system=False)
    obj = object.__new__(QualityAIConsistencyMixin)
    obj.current_genre = "日常"
    obj._get_cached_worldview_fusion = lambda: SimpleNamespace(
        narrative_constraints=["小店日常与邻里关系"], components=[],
        structure_status="narrative_only",
    )
    assert obj._needs_power_level_check() is False


def test_placeholder_power_cards_are_not_verifiable_rules():
    from core.worldview_contract import has_verifiable_power_rules

    world = {"cards": [{"detail": {
        "rules": ["待LLM补充题材规则"], "abilities": [], "costs": [], "limitations": [],
    }}]}
    assert has_verifiable_power_rules({}, world) is False
    assert has_verifiable_power_rules(
        {}, {"cards": [{"detail": {"rules": ["共感每次累计丢失一段自身记忆"]}}]},
    ) is True


def test_power_check_without_verifiable_rules_is_explicitly_not_evaluated():
    obj = object.__new__(QualityAIConsistencyMixin)
    obj._needs_power_level_check = lambda: True
    result = obj._check_power_level_consistency_ai("正文", 1, {
        "chapters": [{"chapter_num": 1}], "power_system": {},
        "world_setting": {"cards": [{"detail": {"rules": ["待LLM补充题材规则"]}}]},
    })
    assert result["score"] is None
    assert result["not_evaluated"] is True
    assert result["not_applicable"] is True


def test_negative_revelation_placeholder_does_not_create_false_premature_issue():
    obj = object.__new__(QualityAIConsistencyMixin)
    obj.quality_pass_threshold = 60
    result = obj._lore_result({
        "is_compliant": True, "score": 95, "issues": [], "suggestions": [],
        "premature_revelations": ["无提前揭露内容"], "missed_revelations": [],
    })
    assert result["passed"] is True
    assert result["score"] == 95
    assert "提前揭露" not in result["issue"]


def test_actual_premature_revelation_still_fails():
    obj = object.__new__(QualityAIConsistencyMixin)
    obj.quality_pass_threshold = 60
    result = obj._lore_result({
        "is_compliant": True, "score": 95, "issues": [], "suggestions": [],
        "premature_revelations": ["第三章才揭示的记忆税制被提前完整说明"],
    })
    assert result["passed"] is False
    assert result["score"] == 40
    assert "记忆税制" in result["issue"]
