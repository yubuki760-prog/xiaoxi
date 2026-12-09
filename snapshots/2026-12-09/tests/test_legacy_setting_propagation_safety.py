"""Setting propagation must distinguish verified no-conflict from detection failure."""
from core.ai_controller_demand_support import _setting_change_feedback
from core.setting_change_propagator import SettingChangePropagator


class _BrokenConflictEngine:
    def detect_conflicts(self, content):
        raise RuntimeError("engine unavailable")


class _ConflictEngine:
    def __init__(self, result):
        self.result = result

    def detect_conflicts(self, content):
        return self.result


def _change():
    return {"setting_id": "genre", "content": {"new_genre": "悬疑"}}


def test_detection_exception_is_explicit_unverified():
    propagator = SettingChangePropagator()
    propagator._conflict_engine = _BrokenConflictEngine()

    result = propagator.propagate_change(_change())

    assert result["propagated"] is True
    assert result["detection_ok"] is False
    assert result["conflicts"] == []
    assert "未完成" in result["detection_error"]


def test_feedback_does_not_claim_safe_when_detection_failed():
    feedback = _setting_change_feedback(
        "MODIFY", "genre", "题材调整", [],
        {"propagated": True, "detection_ok": False, "conflicts": [], "detection_error": "未完成"},
    )

    assert "冲突检测未完成" in feedback
    assert "✅ 无冲突" not in feedback
    assert "已安全传播" not in feedback


def test_normal_no_conflict_and_conflict_feedback_are_unchanged():
    propagator = SettingChangePropagator()
    propagator._conflict_engine = _ConflictEngine({"conflicts": []})
    clean = propagator.propagate_change(_change())
    assert clean["detection_ok"] is True
    assert "无冲突" in _setting_change_feedback("MODIFY", "genre", "调整", [], clean)

    propagator._conflict_engine = _ConflictEngine({
        "conflicts": [{"severity": "critical", "setting_id": "world"}]
    })
    conflict = propagator.propagate_change(_change())
    assert len(conflict["conflicts"]) == 1
    assert "检测到 1 个冲突" in _setting_change_feedback("MODIFY", "genre", "调整", [], conflict)
