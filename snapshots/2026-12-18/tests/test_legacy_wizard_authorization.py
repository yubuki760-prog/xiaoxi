"""P43：向导自动写作授权不得早于项目/大纲成功。"""
from __future__ import annotations

import pytest

from core.ai_controller_writing_entry_mixin import _wizard_creation_kwargs
from core.writing_authorization import has_valid_grant
from core.writing_project_creation import create_from_wizard


class Ports:
    current_task_status = "idle"

    def __init__(self):
        self.outline_result = {}

    def _restore_status_for_creation(self, *_args):
        return None

    def _set_creation_allowed(self, *_args):
        return None

    def _auto_generate_outline(self, _plan, _prompt):
        return self.outline_result


class Service:
    def __init__(self, outline_result=None):
        self.ports = Ports()
        self.ports.outline_result = outline_result or {"action": "outline_generated"}
        self.plan: dict = {}

    def reset_terminal_task_status(self):
        return None

    def confirm_commit(self, spec, _original, _prompt):
        return dict(spec)

    def unify_word_counts(self, spec):
        return spec, 100000, 2500, 40

    def build_task_plan(self, spec, _original):
        self.plan = {"task_id": "task-p43"}
        return self.plan, "task-p43", None

    def create_project(self, spec, plan, task_id, prompt, chapters):
        return {"project_dir": "/tmp/p43"}, "/tmp/p43", None

    def generate_project_plan(self, *_args):
        return None

    def _decide_deep_lore(self, _spec):
        return False, [], "off"

    def _run_deep_lore(self, *_args):
        return None

    def post_create_finalize(self, *_args):
        return None


def _call(service, *, create_outline=True, auto_write=True, run_id="run-p43"):
    return create_from_wizard(
        service,
        {"title": "新书", "idea": "一个明确的故事"},
        create_outline=create_outline,
        auto_write=auto_write,
        autonomous_run_id=run_id,
        autonomous_run=True,
    )


def test_command_kwargs_preserve_explicit_autonomous_identity():
    kwargs = _wizard_creation_kwargs({
        "create_outline": True,
        "auto_write": True,
        "autonomous_run": True,
        "autonomous_run_id": "run-command",
    })
    assert kwargs["autonomous_run"] is True
    assert kwargs["autonomous_run_id"] == "run-command"


def test_outline_failure_does_not_grant_auto_write():
    service = Service({"action": "chat", "explanation": "模型加载失败"})

    result = _call(service)

    assert result["status"] == "complete"
    assert "outline_error" in result
    assert not has_valid_grant(service.plan)


def test_outline_state_sync_failure_does_not_grant_auto_write():
    service = Service({
        "action": "outline_generated",
        "state_sync_error": "plan manifest unavailable",
    })

    result = _call(service)

    assert result["status"] == "state_sync_failed"
    assert not has_valid_grant(service.plan)


def test_successful_outline_grants_auto_write():
    service = Service()

    result = _call(service)

    assert result["action"] == "project_created_and_outline_generated"
    assert has_valid_grant(service.plan)
    assert service.plan["writing_authorization"]["run_id"] == "run-p43"


def test_create_without_outline_grants_only_after_project_finalize():
    service = Service()

    result = _call(service, create_outline=False)

    assert result["action"] == "project_created"
    assert has_valid_grant(service.plan)


def test_autonomous_run_requires_run_id_and_does_not_silently_grant():
    service = Service()

    with pytest.raises(ValueError, match="run_id"):
        _call(service, run_id="")
    assert not has_valid_grant(service.plan)
