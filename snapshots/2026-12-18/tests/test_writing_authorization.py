"""显式写作授权来源与自动运行凭证回归。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.writing_authorization import grant, has_valid_grant
from core.writing_authorization_runtime import prepare_generation_authorization
from tests.outline_fixtures import writable_outline


def _psm(outline_confirmed=False, ready=False):
    state = SimpleNamespace(outline_confirmed=outline_confirmed)
    return SimpleNamespace(
        get_state=lambda: state,
        is_ready_for_writing=lambda: ready,
    )


def test_autonomous_grant_requires_run_id():
    plan = {"task_id": "t1"}
    with pytest.raises(ValueError, match="run_id"):
        grant(plan, "autonomous_run")
    assert not has_valid_grant(plan)


def test_user_write_request_is_explicit_grant_without_fake_autonomy():
    plan = {"task_id": "t1"}
    grant(plan, "user_write_request")
    assert has_valid_grant(plan)
    assert plan["writing_authorization"]["source"] == "user_write_request"


def test_missing_grant_blocks_unconfirmed_outline():
    psm = _psm()
    owner = SimpleNamespace(project_state=psm)
    result = prepare_generation_authorization(owner, {"task_id": "t1"})
    assert result["status"] == "writing_authorization_required"
    assert "未开始正文" in result["explanation"]


def test_ready_psm_remains_valid_for_continuation_without_new_grant():
    psm = _psm(outline_confirmed=True, ready=True)
    owner = SimpleNamespace(project_state=psm)
    assert prepare_generation_authorization(owner, {"task_id": "t1"}) is None


def test_confirmed_outline_recovers_closed_permission_through_legal_state_chain():
    from core.project_state_manager import ProjectStatus

    psm = _psm(outline_confirmed=True, ready=False)
    psm.get_status = lambda: ProjectStatus.OUTLINE_CONFIRMED
    psm.get_status_legacy = lambda: "outline_confirmed"
    psm.set_outline_exists = lambda *_args, **_kwargs: True
    psm.set_outline_confirmed = lambda *_args, **_kwargs: True
    calls = []
    owner = SimpleNamespace(
        project_state=psm,
        task_planner=SimpleNamespace(update_plan_status=lambda *_args, **_kwargs: None),
        _set_task_status=lambda status: calls.append(status) or True,
        _set_creation_allowed=lambda *_args, **_kwargs: None,
    )
    assert prepare_generation_authorization(owner, {"task_id": "t1"}) is None
    assert calls == ["in_progress"]


def test_autonomous_grant_persists_confirmation_and_writing_state():
    from core.project_state_manager import ProjectStatus

    psm = _psm(outline_confirmed=False, ready=False)
    current = {"status": "spec_confirmed"}
    transitions = []

    def transition(status, **_kwargs):
        current["status"] = ProjectStatus(status).value
        transitions.append(current["status"])
        return True

    def confirm(*_args, **_kwargs):
        psm.get_state().outline_confirmed = True
        current["status"] = "outline_confirmed"
        return True

    psm.get_status = lambda: ProjectStatus(current["status"])
    psm.get_status_legacy = lambda: current["status"]
    psm.transition_to = transition
    psm.set_outline_exists = lambda *_args, **_kwargs: True
    psm.set_outline_confirmed = confirm
    saved = []
    planner = SimpleNamespace(
        update_plan_status=lambda *_args, **_kwargs: None,
        update_plan=lambda task_id, updates: saved.append((task_id, updates)) or True,
    )
    calls = []
    owner = SimpleNamespace(
        project_state=psm,
        outline_manager=SimpleNamespace(
            get_outline=lambda _task_id: writable_outline(),
            confirm_outline=lambda _task_id: {"success": True},
        ),
        task_planner=planner,
        current_task_status="spec_confirmed",
        _set_task_status=lambda status: calls.append(status) or True,
        _set_creation_allowed=lambda *_args, **_kwargs: None,
    )
    plan = {"task_id": "t1"}
    grant(plan, "autonomous_run", run_id="run-1")
    assert prepare_generation_authorization(owner, plan) is None
    assert transitions == ["outline_generating", "outline_generated"]
    assert calls == ["in_progress"]
    assert saved[0][0] == "t1"
    assert saved[0][1]["writing_authorization"]["run_id"] == "run-1"
