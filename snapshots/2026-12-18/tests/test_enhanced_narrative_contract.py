"""增强叙事引擎的真实调用契约与伏笔时效回归。"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.emotional_resonance_engine import EmotionType
from core.enhanced_narrative_engine import ConflictType, EnhancedNarrativeEngine
from core.writing_collaboration_layer import CollaborationConfig, WritingCollaborationLayer


@pytest.fixture
def engine():
    EnhancedNarrativeEngine.reset_instance()
    instance = EnhancedNarrativeEngine()
    yield instance
    EnhancedNarrativeEngine.reset_instance()


def test_writing_collaboration_narrative_step_does_not_swallow_contract_error(engine):
    logs: list[str] = []
    layer = WritingCollaborationLayer(
        SimpleNamespace(),
        config=CollaborationConfig(
            enable_multi_pass=False,
            enable_style_transfer=False,
            enable_deep_context=False,
            enable_self_healing=False,
        ),
        log_callback=lambda message, level="INFO": logs.append(f"{level}:{message}"),
    )
    layer._narrative_engine = engine

    result = layer._execute_narrative_enhancement(
        "林越推开门，真相终于摆在眼前。为什么会这样？",
        "task-1",
        3,
        {"project_id": "novel-a"},
    )

    assert result.startswith("林越推开门")
    assert not any("叙事增强失败" in message for message in logs), logs
    assert any("叙事分析" in message for message in logs), logs


def test_overdue_seed_remains_queryable_and_generates_one_actionable_warning(engine):
    engine.plant_foreshadowing("old", "旧伏笔", planted_chapter=1, target_payoff_chapter=2)

    pending = engine.get_pending_foreshadowing("novel-a", current_chapter=5)
    suggestions = engine.get_foreshadowing_suggestions("novel-a", current_chapter=5)

    assert [seed.seed_id for seed in pending] == ["old"]
    assert len(suggestions) == 1
    assert suggestions[0].category == "foreshadowing"
    assert "已过期" in suggestions[0].description
    assert 0.0 <= suggestions[0].expected_impact <= 1.0


def test_get_emotional_arc_returns_current_chapter_and_empty_state(engine):
    engine.design_emotional_arc("novel-a", total_chapters=6)
    engine.record_actual_emotion("novel-a", 2, EmotionType.TENSION, 0.72)

    current = engine.get_emotional_arc("novel-a", 2)
    missing = engine.get_emotional_arc("novel-b", 1)

    assert current["chapter_num"] == 2
    assert current["current_emotion"] == EmotionType.TENSION.value
    assert current["current_intensity"] == pytest.approx(0.72)
    assert current["target_intensity"] > 0
    assert missing["current_emotion"] is None
    assert missing["points"] == []


def test_get_conflict_status_reports_active_and_balance(engine):
    assert engine.get_conflict_status("novel-a")["total"] == 0

    engine.register_conflict(
        "c1", ConflictType.MAN_VS_MAN, "对立", start_chapter=1, peak_chapter=3, end_chapter=8
    )
    status = engine.get_conflict_status("novel-a")

    assert status["total"] == 1
    assert status["active"] == 1
    assert status["conflicts"][0]["conflict_id"] == "c1"
