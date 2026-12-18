"""大纲确认质量门：无效或未落盘的确认不得派发正文。"""

from __future__ import annotations

from types import SimpleNamespace

from core.outline_application_service import OutlineApplicationService
from tests.outline_fixtures import writable_outline


class _Planner:
    def __init__(self):
        self.status_updates = []

    def list_pending_tasks(self):
        return [{"task_id": "t1", "status": "outline_generated", "total_chapters": 1}]

    def list_pending_progress(self):
        return []

    def update_plan_status(self, task_id, status, metadata=None):
        self.status_updates.append((task_id, status, metadata or {}))

    def get_plan(self, task_id):
        return {"task_id": task_id, "status": "outline_generated"}


class _Manager:
    def __init__(self, outline):
        self.outline = outline
        self.confirmed = []
        self.saved = 0

    def get_outline(self, task_id):
        del task_id
        return self.outline

    def confirm_outline(self, task_id):
        self.confirmed.append(task_id)
        return {"success": True}

    def auto_save(self):
        self.saved += 1


def _owner(outline):
    planner = _Planner()
    manager = _Manager(outline)
    owner = SimpleNamespace(
        task_planner=planner,
        outline_manager=manager,
        state_manager=None,
        reconciliation_engine=None,
        project_state=None,
        current_task_status="outline_generated",
        creation_allowed=False,
        batch_calls=[],
        logs=[],
    )
    owner._log = lambda message, level="INFO": owner.logs.append((message, level))
    owner._set_task_status = lambda status: setattr(owner, "current_task_status", status)
    owner._set_creation_allowed = lambda allowed, reason="": setattr(owner, "creation_allowed", allowed)
    owner._generate_chapters_batch = lambda plan, start, end: owner.batch_calls.append((plan, start, end)) or {
        "action": "chapters_generated"
    }
    owner._handle_resume_task = lambda prompt: None
    owner._recover_pending_project = lambda: []
    owner._recover_plan_from_outline = lambda: None
    owner._default_plan = lambda: {}
    return owner


def test_incomplete_outline_is_rejected_before_confirmation_or_writing():
    outline = {"title": "残缺大纲", "chapters": [{"chapter_num": 1}]}
    owner = _owner(outline)

    result = OutlineApplicationService(owner).confirm("确认大纲")

    assert result["success"] is False
    assert result["outline_validation_failed"] is True
    assert owner.outline_manager.confirmed == []
    assert owner.task_planner.status_updates == []
    assert owner.batch_calls == []
    assert owner.creation_allowed is False


def test_confirmation_persistence_failure_blocks_writing(monkeypatch):
    owner = _owner(writable_outline())
    monkeypatch.setattr(
        owner.outline_manager, "confirm_outline",
        lambda _task_id: {"success": False, "error": "确认写盘失败"},
    )

    result = OutlineApplicationService(owner).confirm("确认大纲")

    assert result["success"] is False
    assert "确认写盘失败" in result["explanation"]
    assert owner.task_planner.status_updates == []
    assert owner.batch_calls == []
    assert owner.creation_allowed is False


def test_real_psm_confirmation_persists_flags_and_project_identity(tmp_path):
    from core.ai_controller import AIController
    from core.project_state_manager import ProjectStateManager, ProjectStatus

    previous = ProjectStateManager._instance
    ProjectStateManager.reset_instance_for_test()
    try:
        psm = ProjectStateManager.get_instance()
        psm.initialize(log_callback=lambda *_args, **_kwargs: None)
        psm.set_project_info(
            project_id="proj-safe", task_id="t1", project_dir=str(tmp_path),
            source="test",
        )
        for status in (ProjectStatus.PLANNING, ProjectStatus.SPEC_CONFIRMED,
                       ProjectStatus.OUTLINE_GENERATING, ProjectStatus.OUTLINE_GENERATED):
            assert psm.transition_to(status, source="test")

        owner = _owner(writable_outline())
        owner.project_state = psm
        owner._set_task_status = lambda status: AIController._set_task_status(owner, status)
        result = OutlineApplicationService(owner).confirm("确认大纲")

        assert result["action"] == "chapters_generated"
        state = psm.get_state()
        assert state.status == ProjectStatus.IN_PROGRESS
        assert state.spec_confirmed is True
        assert state.outline_confirmed is True
        assert state.creation_allowed is True
        assert state.project_id == "proj-safe"
        assert state.project_dir == str(tmp_path)
        assert (tmp_path / "system" / "project_state.json").is_file()
    finally:
        ProjectStateManager._instance = previous


def test_writing_recovery_rejects_incomplete_outline_before_state_change():
    from core.ai_controller_outline_actions_mixin import AIOutlineActionMixin

    owner = _owner({"title": "空壳", "chapters": [{"chapter_num": 1}]})
    owner.outline_manager = SimpleNamespace(get_outline=lambda _task_id: owner.outline_manager.outline)
    owner.outline_manager.outline = {"title": "空壳", "chapters": [{"chapter_num": 1}]}
    owner._outline_exists_for_task = lambda task_id: owner.outline_manager.get_outline(task_id)
    owner._recover_writing_from_outline = lambda _task_id: (_ for _ in ()).throw(
        AssertionError("无效大纲不得进入状态恢复")
    )

    AIOutlineActionMixin._fallback_grant_writing_access(
        owner, {"task_id": "t1", "status": "outline_generated"},
    )

    assert owner.creation_allowed is False
    assert owner.current_task_status == "outline_generated"
    assert owner.task_planner.status_updates == []


def test_final_readiness_gate_rejects_empty_chapter_shell(tmp_path):
    from core.outline_readiness_gate import ensure_outline_ready

    manager = _Manager({"title": "空壳", "chapters": [{"chapter_num": 1}]})
    generator = SimpleNamespace(outline_manager=manager)
    plan = {"task_id": "t1", "project_dir": str(tmp_path), "total_chapters": 1}

    gate = ensure_outline_ready(
        chapter_generator=generator, task_id="t1", task_plan=plan, chapter_num=1,
    )

    assert gate.ok is False
    assert any("缺少标题" in item for item in gate.diagnostics)


def test_valid_outline_confirmation_precedes_writing():
    owner = _owner(writable_outline())

    result = OutlineApplicationService(owner).confirm("确认大纲")

    assert result["action"] == "chapters_generated"
    assert owner.outline_manager.confirmed == ["t1"]
    assert owner.current_task_status == "in_progress"
    assert owner.creation_allowed is True
    assert len(owner.batch_calls) == 1
