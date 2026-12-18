"""真实批量写作入口的授权前置回归。"""

from __future__ import annotations

from types import SimpleNamespace


def test_batch_permission_restores_explicit_grant_before_psm_block():
    from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin
    from core.writing_authorization import grant

    calls = []

    class Host(AIChapterActionHandlerMixin):
        project_state = None
        current_task_status = "outline_generated"
        task_planner = SimpleNamespace()
        outline_manager = SimpleNamespace()

        def _set_task_status(self, status):
            calls.append(status)
            return True

    controller = Host()
    controller.project_state = None
    controller.current_task_status = "outline_generated"
    controller.task_planner = SimpleNamespace(
        update_plan=lambda *_args: True,
        update_plan_status=lambda *_args, **_kwargs: None,
    )
    controller.outline_manager = SimpleNamespace(
        get_outline=lambda _task_id: {"chapters": [{"title": "第一章", "summary": "因果完整的一章"}]},
        confirm_outline=lambda _task_id: {"success": True},
    )
    plan = {"task_id": "t1"}
    grant(plan, "autonomous_run", run_id="run-1")
    assert AIChapterActionHandlerMixin._gcb_generation_permission(controller, plan) is None
    assert calls == ["outline_confirmed", "in_progress"]
