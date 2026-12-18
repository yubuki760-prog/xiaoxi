"""章节重写请求的删除范围与当前意图参数一致性。"""

from __future__ import annotations

import pytest

from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin


class _RewriteHost(AIChapterActionHandlerMixin):
    current_task_id = "t1"
    current_intent_params = {}
    creation_allowed = True

    def __init__(self):
        self.deleted = []
        self.writing_calls = []

    def _log(self, *args, **kwargs):
        pass

    def _get_current_task_id(self):
        return self.current_task_id

    def _sync_writing_readiness(self, task_plan):
        pass

    def _fallback_grant_writing_access(self, task_plan):
        pass

    def _handle_chapter_writing(self, prompt, **kwargs):
        self.writing_calls.append(kwargs)
        return {"action": "chapter_writing"}


@pytest.mark.parametrize(("old", "explicit", "prompt", "expected"), [
    ({"target_chapters": [3]}, {"target_chapters": [5]}, "重写第5章", [5]),
    ({"target_chapters": [3]}, None, "重写第5章", [5]),
    ({}, {"target_chapters": [5, 6]}, "重写第5、6章", [5, 6]),
])
def test_rewrite_writing_receives_current_delete_scope(
    monkeypatch, old, explicit, prompt, expected,
):
    import core.ai_controller_chapter_actions_mixin as actions

    host = _RewriteHost()
    host.current_intent_params = old
    monkeypatch.setattr(
        actions, "_delete_chapter_dirs",
        lambda _ctrl, _project, targets, backup_out=None: host.deleted.extend(targets) or len(targets),
    )
    plan = {"task_id": "t1", "project_dir": "unused", "total_chapters": 20}
    host.task_planner = type("Planner", (), {"get_plan": lambda self, _id: plan})()

    result = host._handle_chapter_rewrite(prompt, params=explicit)

    assert result["action"] == "chapter_writing"
    assert host.deleted == expected
    assert host.writing_calls[0]["params"]["target_chapters"] == expected
    assert host.current_intent_params == old


def test_rewrite_without_explicit_chapter_keeps_current_fallback(monkeypatch):
    import core.ai_controller_chapter_actions_mixin as actions

    host = _RewriteHost()
    host.current_intent_params = {"target_chapters": [7]}
    monkeypatch.setattr(
        actions, "_delete_chapter_dirs",
        lambda _ctrl, _project, targets, backup_out=None: host.deleted.extend(targets) or len(targets),
    )
    plan = {"task_id": "t1", "project_dir": "unused", "total_chapters": 20}
    host.task_planner = type("Planner", (), {"get_plan": lambda self, _id: plan})()

    host._handle_chapter_rewrite("重新写这一章", params=None)

    assert host.deleted == [7]
    assert host.writing_calls[0]["params"]["target_chapters"] == [7]
