"""Unmeasured self-portrait defaults must not drive generation decisions."""
import pytest

from core.ai_controller_intent_state_mixin import AIIntentStateMixin
from core.ai_controller_routing_helpers import _ask_ai_self_cognition_prompt
from core.self_cognition_navigator import SelfCognitionNavigator
from core.self_portrait_engine import ScoreCard, SelfPortrait, SelfPortraitEngine


class _IntentController(AIIntentStateMixin):
    def __init__(self, portrait):
        self.self_portrait_engine = type("Engine", (), {
            "get_current_portrait": lambda self: portrait,
        })()


def test_default_portrait_is_unmeasured_and_has_no_fake_scores():
    portrait = SelfPortraitEngine().get_current_portrait()
    assert portrait is not None
    assert portrait.measured is False
    assert portrait.data_source == "unmeasured_default"
    assert portrait.capability_scores == {}
    assert portrait.overall_health == 0.5


def test_navigator_rejects_unmeasured_portrait_scores(monkeypatch):
    navigator = SelfCognitionNavigator.__new__(SelfCognitionNavigator)
    portrait = SelfPortrait()
    monkeypatch.setattr(
        "core.self_portrait_engine.get_self_portrait_engine",
        lambda: type("Engine", (), {"get_current_portrait": lambda self: portrait})(),
    )

    assert navigator._has_valid_portrait() is False
    assert navigator._get_capability_proficiency("chapter_writing") == 0.5
    assert navigator._get_capability_reliability("chapter_writing") == 0.5


def test_intent_confidence_ignores_unmeasured_portrait():
    portrait = SelfPortrait()
    portrait.overall_health = 0.1
    controller = _IntentController(portrait)

    assert controller._assess_action_confidence("chapter_writing", "写一章") == 0.5


def test_measured_portrait_remains_usable():
    portrait = SelfPortrait()
    portrait.measured = True
    portrait.data_source = "runtime_evidence"
    portrait.overall_health = 0.9
    portrait.capability_scores["chapter_generator"] = ScoreCard(
        proficiency=0.9, reliability=0.8, success_rate=0.85,
    )
    controller = _IntentController(portrait)

    assert controller._assess_action_confidence("chapter_writing", "写一章") == pytest.approx(0.86)


def test_legacy_prompt_does_not_present_unmeasured_health():
    controller = _IntentController(SelfPortrait())
    controller.cognition_navigator = None

    prompt = _ask_ai_self_cognition_prompt(controller)

    assert "尚未实测" in prompt
    assert "健康度=50.0%" not in prompt
