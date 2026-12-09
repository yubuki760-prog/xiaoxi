"""批量正文生成前的统一写作许可：真实工程未确认不得进入大纲/正文生成。"""
from types import SimpleNamespace

from core.writing_generation_permission import generation_permission_block


def test_unbound_real_psm_blocks_even_with_valid_project_dir():
    psm = SimpleNamespace(
        get_project_id=lambda: "", get_task_id=lambda: "",
        get_project_dir=lambda: "", is_ready_for_writing=lambda: False,
        get_status_legacy=lambda: "none",
        get_state=lambda: SimpleNamespace(spec_confirmed=False, outline_confirmed=False, creation_allowed=False),
    )
    plan = {"task_id": "task_1", "project_dir": "C:/tmp/project"}
    result = generation_permission_block(psm, plan, current_project_id="proj_1")
    assert result is not None
    assert result["status"] == "writing_permission_denied"
    assert "outline_confirmed" in result["explanation"] or "大纲" in result["explanation"]


def test_bound_but_outline_unconfirmed_blocks():
    state = SimpleNamespace(spec_confirmed=True, outline_confirmed=False, creation_allowed=False)
    psm = SimpleNamespace(
        get_project_id=lambda: "proj_1", get_task_id=lambda: "task_1",
        get_project_dir=lambda: "C:/tmp/project", is_ready_for_writing=lambda: False,
        get_status_legacy=lambda: "outline_generated", get_state=lambda: state,
    )
    plan = {"task_id": "task_1", "project_dir": "C:/tmp/project"}
    result = generation_permission_block(psm, plan, current_project_id="proj_1")
    assert result is not None
    assert result["task_id"] == "task_1"


def test_ready_psm_allows_writing():
    psm = SimpleNamespace(
        get_project_id=lambda: "proj_1", get_task_id=lambda: "task_1",
        get_project_dir=lambda: "C:/tmp/project", is_ready_for_writing=lambda: True,
    )
    plan = {"task_id": "task_1", "project_dir": "C:/tmp/project"}
    assert generation_permission_block(psm, plan, current_project_id="proj_1") is None


def test_missing_psm_for_real_plan_is_not_silently_allowed():
    plan = {"task_id": "task_1", "project_dir": "C:/tmp/project"}
    result = generation_permission_block(
        None, plan, current_project_id="proj_1", require_real_state=True,
    )
    assert result is not None
    assert result["status"] == "writing_state_unavailable"


def test_legacy_plan_without_project_dir_keeps_unit_host_compatibility():
    assert generation_permission_block(None, {"task_id": "task_1"}, current_project_id=None) is None
