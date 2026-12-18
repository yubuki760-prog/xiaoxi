"""CDT enhancement must preserve instance overrides and be idempotent."""
import pytest

from core.ai_controller_cdt import enhance_ai_controller, track_ai_call
from core.capability_degradation import DegradationLevel


class _Controller:
    def ask_ai(self, prompt, **kwargs):
        return {"success": True, "source": "class", "prompt": prompt}

    def generate_chapter(self, **kwargs):
        return {"success": True, "source": "class"}


def test_enhance_preserves_instance_override():
    controller = _Controller()
    calls = []

    def instance_ask(prompt, **kwargs):
        calls.append(prompt)
        return {"success": True, "source": "instance"}

    controller.ask_ai = instance_ask
    enhance_ai_controller(controller)

    result = controller.ask_ai("hello")
    assert result["source"] == "instance"
    assert calls == ["hello"]
    assert controller._ai_call_stats["llm_generation"]["total"] == 1


def test_enhance_is_idempotent_and_keeps_original_bound_method():
    controller = _Controller()
    enhance_ai_controller(controller)
    wrapped = controller.ask_ai
    original = controller._ask_ai_original

    enhance_ai_controller(controller)

    assert controller.ask_ai is wrapped
    assert controller._ask_ai_original == original
    assert controller._ai_call_stats == {}


def test_disabled_cdt_does_not_change_result_or_count():
    controller = _Controller()
    enhance_ai_controller(controller)
    controller.disable_cdt()

    assert controller.ask_ai("x")["source"] == "class"
    assert controller._ai_call_stats == {}


def test_track_ai_call_uses_explicit_fallback_level(monkeypatch):
    controller = _Controller()
    enhance_ai_controller(controller)
    calls = []

    def record_degradation(**kwargs):
        calls.append(kwargs)

    monkeypatch.setattr(controller._cdt_tracker, "register_degradation", record_degradation)

    @track_ai_call("polish", fallback_level=DegradationLevel.MINIMAL)
    def failed_polish(self):
        return {"success": False}

    assert failed_polish(controller)["success"] is False
    assert calls[0]["level"] == DegradationLevel.MINIMAL


def test_track_ai_call_reraises_original_exception(monkeypatch):
    controller = _Controller()
    enhance_ai_controller(controller)
    monkeypatch.setattr(controller._cdt_tracker, "register_degradation", lambda **kwargs: None)

    @track_ai_call("polish")
    def broken(self):
        raise RuntimeError("original")

    with pytest.raises(RuntimeError, match="original"):
        broken(controller)
