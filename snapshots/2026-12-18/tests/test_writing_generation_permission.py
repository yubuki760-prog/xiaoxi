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


def test_missing_task_binding_blocks_even_if_psm_ready_flag_is_stale():
    state = SimpleNamespace(spec_confirmed=True, outline_confirmed=True, creation_allowed=True)
    psm = SimpleNamespace(
        get_project_id=lambda: "proj_1", get_task_id=lambda: "",
        get_project_dir=lambda: "C:/tmp/project", is_ready_for_writing=lambda: True,
        get_status_legacy=lambda: "in_progress", get_state=lambda: state,
    )
    plan = {"task_id": "task_1", "project_dir": "C:/tmp/project"}
    result = generation_permission_block(psm, plan, current_project_id="proj_1")
    assert result is not None
    assert result["status"] == "writing_permission_denied"
    assert "任务" in result["explanation"]


def test_missing_psm_for_real_plan_is_not_silently_allowed():
    plan = {"task_id": "task_1", "project_dir": "C:/tmp/project"}
    result = generation_permission_block(
        None, plan, current_project_id="proj_1", require_real_state=True,
    )
    assert result is not None
    assert result["status"] == "writing_state_unavailable"


def test_legacy_plan_without_project_dir_keeps_unit_host_compatibility():
    assert generation_permission_block(None, {"task_id": "task_1"}, current_project_id=None) is None


def _ready_psm(project_dir):
    return SimpleNamespace(
        get_project_id=lambda: "proj_1", get_task_id=lambda: "task_1",
        get_project_dir=lambda: str(project_dir), is_ready_for_writing=lambda: True,
        get_status_legacy=lambda: "in_progress",
    )


def test_ready_psm_cannot_write_with_placeholder_machine_outline(tmp_path):
    import json

    outline_dir = tmp_path / "01_大纲"
    outline_dir.mkdir()
    (outline_dir / "machine_outline.json").write_text(json.dumps({
        "chapters": [{"chapter_num": 1, "title": "第1章", "summary": "新环境挑战",
                      "_generated_by": "rule_fallback"}],
    }), encoding="utf-8")
    plan = {"task_id": "task_1", "project_dir": str(tmp_path)}
    result = generation_permission_block(_ready_psm(tmp_path), plan, current_project_id="proj_1")
    assert result is not None
    assert result["status"] == "outline_placeholder_blocked"
    assert "占位" in result["explanation"]


def test_ready_psm_allows_real_chapter_outline(tmp_path):
    import json

    outline_dir = tmp_path / "01_大纲"
    outline_dir.mkdir()
    (outline_dir / "machine_outline.json").write_text(json.dumps({
        "chapters": [{"chapter_num": 1, "title": "物证", "summary": "修复旧物发现线索"}],
    }), encoding="utf-8")
    plan = {"task_id": "task_1", "project_dir": str(tmp_path)}
    assert generation_permission_block(_ready_psm(tmp_path), plan, current_project_id="proj_1") is None


def test_outline_confirmation_rejects_placeholder_even_with_summary():
    from core.outline_confirmation_guard import validation_error

    reason = validation_error({"chapters": [{
        "chapter_num": 1, "title": "第1章", "summary": "新环境遇到挑战",
        "key_scenes": ["主要场景"], "_generated_by": "rule_fallback",
    }]})
    assert "占位" in reason and "重新生成" in reason


def test_outline_constraints_task_identity_overrides_empty_project_plan():
    from core.outline_constraint_mixin import OutlineConstraintMixin

    constraints = OutlineConstraintMixin._merge_writing_constraints(
        object(),
        {"writing_constraints": {"protagonist_name": "错误", "protagonist_pronoun": ""}},
        {"main_character": "沈砚秋", "main_character_pronoun": "她"},
    )
    assert constraints["protagonist_name"] == "沈砚秋"
    assert constraints["protagonist_pronoun"] == "她"
