"""题材转变必须区分计划已保存、传播失败与设定卡更新失败。"""
from __future__ import annotations

from core.ai_controller_demand_actions_mixin import AIDemandActionMixin


class _Planner:
    def __init__(self, result=True):
        self.result = result
        self.updated = []

    def get_plan(self, _task_id):
        return {"genre": "都市", "project_dir": "project", "current_chapter": 3}

    def update_plan(self, task_id, plan):
        self.updated.append((task_id, dict(plan)))
        return self.result


class _Host(AIDemandActionMixin):
    def __init__(self, planner):
        self.task_planner = planner
        self.current_task_id = "task-1"
        self._setting_card_manager = None
        self.logs = []

    def _log(self, message, **_kwargs):
        self.logs.append(message)


def _run(monkeypatch, host, *, propagate=None, cards=None):
    import core.ai_controller_demand_actions_mixin as actions

    monkeypatch.setattr(
        actions, "_genre_shift_resolve_new_genre", lambda *_args: "科幻",
    )
    monkeypatch.setattr(
        actions, "_genre_shift_propagate_change",
        lambda *_args: propagate or {"success": True},
    )
    monkeypatch.setattr(
        actions, "_genre_shift_update_setting_cards",
        lambda *_args: cards or {"success": True},
    )
    return host._handle_genre_shift_request("把题材换成科幻")


def test_plan_save_failure_is_not_success(monkeypatch):
    host = _Host(_Planner(result=False))
    result = _run(monkeypatch, host)
    assert result.get("success") is False
    assert result["status"] == "plan_save_failed"
    assert "未保存" in result["explanation"]


def test_plan_save_failure_restores_caller_plan_genre():
    from core.ai_controller_demand_support import _genre_shift_update_task_plan

    class RejectingPlanner:
        def update_plan(self, _task_id, _plan):
            return False

    plan = {"genre": "都市", "genre_shift": {"from": "旧"}}
    result = _genre_shift_update_task_plan(
        RejectingPlanner(), plan, "task-1", "科幻", "都市", "换成科幻",
    )
    assert result["success"] is False
    assert plan["genre"] == "都市"
    assert plan["genre_shift"] == {"from": "旧"}


def test_propagation_failure_is_partial(monkeypatch):
    host = _Host(_Planner())
    result = _run(monkeypatch, host, propagate={"success": False, "error": "propagator down"})
    assert result.get("success") is False
    assert result["status"] == "partial"
    assert result["failures"] == ["题材变更传播：propagator down"]


def test_setting_card_failure_is_partial(monkeypatch):
    host = _Host(_Planner())
    result = _run(monkeypatch, host, cards={"success": False, "error": "ledger locked"})
    assert result.get("success") is False
    assert result["status"] == "partial"
    assert result["failures"] == ["设定卡更新：ledger locked"]


def test_all_steps_saved_reports_success(monkeypatch):
    host = _Host(_Planner())
    result = _run(monkeypatch, host)
    assert result.get("success") is True
    assert result["status"] == "saved"
    assert host.task_planner.updated[0][1]["genre"] == "科幻"
