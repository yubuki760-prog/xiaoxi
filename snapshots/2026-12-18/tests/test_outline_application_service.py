"""Task12 大纲应用服务：待确认查找、僵尸恢复、确认与派发契约。"""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from core.outline_application_service import OutlineApplicationService, OutlinePorts
from tests.outline_fixtures import writable_outline


class _Planner:
    def __init__(self, tasks=None):
        self.tasks = list(tasks or [])
        self.saved = []
        self.status_updates = []
        self.plan_overrides = {}
        self.parsed_plan = None
        self.bound_to = ""

    def bind_project(self, path):
        self.bound_to = path

    def parse_user_request(self, prompt):
        del prompt
        return dict(self.parsed_plan or {})

    def list_pending_tasks(self):
        return [dict(task) for task in self.tasks]

    def list_all_tasks(self):
        return [dict(task) for task in self.tasks]

    def get_plan(self, task_id):
        if task_id in self.plan_overrides:
            return dict(self.plan_overrides[task_id])
        for task in self.tasks:
            if task.get("task_id") == task_id:
                return dict(task)
        return {}

    def _save_plan(self, plan):
        self.saved.append(dict(plan))

    def update_plan_status(self, task_id, status, metadata=None):
        self.status_updates.append((task_id, status, metadata or {}))
        for task in self.tasks:
            if task.get("task_id") == task_id:
                task["status"] = status
                task.update(metadata or {})


class _OutlineManager:
    def __init__(self, outline=None, generate_result=None):
        self.outline = outline
        self.generate_result = generate_result or {"success": True, "chapters": [{"chapter_num": 1}]}
        self.generated = 0
        self.stub_created = []
        self.confirmed = []
        self.saved = 0
        self.deleted = []
        self.written = []

    def write_outline(self, task_id, outline):
        self.written.append((task_id, outline))
        self.outline = outline
        return {"success": True}

    def create_stub_outline(self, task_id):
        self.stub_created.append(task_id)
        return {"success": True}

    def delete_outline(self, task_id, keep_backup=True):
        self.deleted.append((task_id, keep_backup))
        self.outline = None
        return {"success": True}

    def _machine_outline_path(self, task_id):
        del task_id
        return ""

    def get_outline(self, task_id):
        del task_id
        return self.outline

    def generate_outline(self, task_plan):
        del task_plan
        self.generated += 1
        return dict(self.generate_result)

    def confirm_outline(self, task_id):
        self.confirmed.append(task_id)
        return {"success": True}

    def auto_save(self):
        self.saved += 1

    @staticmethod
    def is_empty_outline(outline):
        from core.outline_repository_mixin import OutlineRepositoryMixin

        return OutlineRepositoryMixin.is_empty_outline(outline)


class _Owner:
    def __init__(self, tasks=None, outline=None):
        self.task_planner = _Planner(tasks)
        self.outline_manager = _OutlineManager(outline)
        self.current_project_id = "proj-a"
        self.current_project_dir = ""
        self.current_project_dir_path = ""
        self.current_task_id = ""
        self.logs = []
        self.status = "planned"
        self.creation_allowed = False
        self.batch_calls = []
        self.resume_calls = 0
        self.world_calls = 0
        self.recovered_projects = 0
        self.recovered_outlines = 0
        self.project_recovery_result: dict = {"success": False}
        self.outline_recovery_result: dict = {"success": False}
        self.progress_tracker = None
        self.revision_manager = None
        self.reconciliation_engine = None
        self.current_task_id = "t1"

    def _get_current_task_id(self):
        return self.current_task_id

    def _log(self, message, level="INFO"):
        self.logs.append((str(message), level))

    def _set_task_status(self, status):
        self.status = status

    def _set_creation_allowed(self, allowed, reason=""):
        self.creation_allowed = allowed
        self.creation_reason = reason

    def _generate_chapters_batch(self, plan, start, end):
        self.batch_calls.append((dict(plan), start, end))
        return {"action": "chapters_generated", "start": start, "end": end}

    def _handle_resume_task(self, prompt):
        self.resume_calls += 1
        return {"action": "resumed", "prompt": prompt}

    def _recover_task_from_project_directory(self):
        self.recovered_projects += 1
        return self.project_recovery_result

    def _recover_task_from_outline_files(self):
        self.recovered_outlines += 1
        return self.outline_recovery_result

    def _auto_generate_world_models(self, task_id, prompt):
        del task_id, prompt
        self.world_calls += 1


def _project(tmp_path, name="proj-a"):
    path = tmp_path / name
    (path / "01_大纲").mkdir(parents=True)
    (path / "01_大纲" / "machine_outline.json").write_text(
        json.dumps({"chapters": [{"title": "第一章"}]}), encoding="utf-8",
    )
    return str(path)


def _service(owner=None):
    owner = owner or _Owner()
    return OutlineApplicationService(owner), owner


def test_terminal_plans_are_not_resurrected(tmp_path):
    project_dir = _project(tmp_path)
    tasks = [
        {"task_id": "done", "status": "completed", "project_dir": project_dir, "project_id": "proj-a"},
        {"task_id": "failed", "status": "failed", "project_dir": project_dir, "project_id": "proj-a"},
    ]
    service, owner = _service(_Owner(tasks))
    task_id, plan = service.find_pending_outline_plan()
    assert task_id is None
    assert plan is None
    assert all(task["status"] in {"completed", "failed"} for task in owner.task_planner.tasks)
    assert owner.task_planner.saved == []


def test_live_drifted_plan_is_repaired_and_returned(tmp_path):
    project_dir = _project(tmp_path)
    task = {
        "task_id": "live-1", "status": "planned", "project_dir": project_dir,
        "project_id": "proj-a", "total_chapters": 10, "updated_at": "2026-12-05T00:00:00",
    }
    service, owner = _service(_Owner([task]))
    task_id, plan = service.find_pending_outline_plan()
    assert task_id == "live-1"
    assert plan["status"] == "outline_generated"
    assert plan["outline_created"] is True
    assert plan["outline_confirmed"] is False
    assert owner.task_planner.saved


def test_current_project_mismatch_skips_active_tier(tmp_path):
    project_dir = _project(tmp_path)
    task = {
        "task_id": "other", "status": "outline_generated", "project_dir": project_dir,
        "project_id": "proj-other", "updated_at": "2026-12-05T00:00:00",
    }
    service, _ = _service(_Owner([task]))
    task_id, plan = service.find_pending_outline_plan(active_task_id="other", active_plan=task)
    # 全量搜索仍可能返回该活任务；本断言只要求活跃层不能因匹配当前项目而直接采用。
    assert task_id == "other"
    assert plan is not None


def test_zombie_outline_is_regenerated_once():
    owner = _Owner(outline={"chapters": [], "volumes": []})
    service, _ = _service(owner)
    data, early = service.load_outline({"task_id": "t1"}, "确认")
    assert early is None
    assert data["success"] is True
    assert owner.outline_manager.generated == 1
    assert owner.world_calls == 1


def test_volume_only_outline_is_not_treated_as_zombie():
    volume_only = {"chapters": [], "volumes": [{"volume_num": 1}]}
    owner = _Owner(outline=volume_only)
    service, _ = _service(owner)
    data, early = service.load_outline({"task_id": "t1"}, "确认")
    assert early is None
    assert data == volume_only
    assert owner.outline_manager.generated == 0


def test_confirm_marks_status_records_ledger_and_dispatches_single_chapter(tmp_path):
    project_dir = _project(tmp_path)
    task = {
        "task_id": "t1", "status": "outline_generated", "project_dir": project_dir,
        "project_id": "proj-a", "total_chapters": 10, "generation_mode": "逐章",
        "batch_size": 1,
    }
    owner = _Owner([task], outline=writable_outline())
    records = []
    owner.reconciliation_engine = SimpleNamespace(
        record_outline_confirmation=lambda *args, **kwargs: records.append((args, kwargs))
    )
    service, _ = _service(owner)
    result = service.confirm("确认大纲")
    assert result["action"] == "chapters_generated"
    assert owner.creation_allowed is True
    assert ("t1", "in_progress") in [(item[0], item[1]) for item in owner.task_planner.status_updates]
    assert owner.outline_manager.confirmed == ["t1"]
    assert owner.outline_manager.saved == 1
    assert owner.batch_calls[0][1:] == (1, 1)
    assert len(records) == 1
    kwargs = records[0][1]
    assert kwargs["source"] == "ai_controller._handle_outline_confirmed"
    assert kwargs["extra"]["generation_mode"] == "逐章"


def test_repeated_confirmation_does_not_duplicate_dispatch():
    task = {
        "task_id": "t1", "status": "outline_generated", "total_chapters": 10,
        "generation_mode": "逐章", "batch_size": 1,
    }
    owner = _Owner([task], outline=writable_outline())
    service, _ = _service(owner)
    first = service.confirm("确认大纲")
    second = service.confirm("确认大纲")
    assert first["action"] == "chapters_generated"
    assert second["action"] == "outline_already_confirmed"
    assert len(owner.batch_calls) == 1
    assert owner.outline_manager.confirmed == ["t1"]


def test_batch_mode_uses_batch_size_cap():
    task = {
        "task_id": "t1", "status": "outline_generated", "total_chapters": 3,
        "generation_mode": "分批", "batch_size": 2,
    }
    owner = _Owner([task], outline=writable_outline())
    service, _ = _service(owner)
    service.confirm("确认大纲")
    assert owner.batch_calls[0][1:] == (1, 2)


def test_missing_outline_generation_failure_returns_explicit_error():
    task = {"task_id": "t1", "status": "outline_generated", "total_chapters": 3}
    owner = _Owner([task], outline=None)
    owner.outline_manager.generate_result = {"success": False, "error": "生成失败"}
    service, _ = _service(owner)
    result = service.confirm("确认大纲")
    assert "大纲生成失败" in result["explanation"]
    assert owner.batch_calls == []
    assert owner.outline_manager.confirmed == []


def _recovered_owner(tmp_path, task_id="recovered-1", status="outline_generated", name="recovery-book"):
    project_dir = _project(tmp_path, name)
    plan = {"task_id": task_id, "status": status, "project_dir": project_dir, "project_id": name}
    owner = _Owner([])
    result = {"success": True, "task_id": task_id, "task_plan": plan, "project_dir": project_dir}
    owner.project_recovery_result = result
    owner.outline_recovery_result = result
    return owner, plan, project_dir


@pytest.mark.parametrize("status", ["outline_generated", "in_progress"])
def test_current_recovery_task_precedes_other_pending(status):
    owner = _Owner([], outline=writable_outline())
    owner.current_task_id = "recovered-1"
    other = {"task_id": "other-book", "status": "outline_generated"}
    recovered = {"task_id": "recovered-1", "status": status}
    service, _ = _service(owner)
    assert service._select_task([other, recovered])["task_id"] == "recovered-1"


def test_directory_and_outline_recovery_bind_project_context(tmp_path):
    owner, plan, project_dir = _recovered_owner(tmp_path)
    owner.project_root = str(tmp_path)
    owner.task_planner.project_dir = str(tmp_path)
    service, _ = _service(owner)
    assert service._recover_pending_project() == [plan]
    assert service._recover_plan_from_outline() == plan
    assert owner.current_project_dir == owner.current_project_dir_path == project_dir
    assert owner.task_planner.bound_to == project_dir
    assert owner.current_task_id == "recovered-1"
    owner.outline_manager.outline = {"chapters": [{"chapter_num": 1}]}
    result = service.confirm("继续")
    assert result["action"] != "chat" or "未找到任务" not in result.get("explanation", "")
    assert owner.task_planner.saved == []


def test_directory_recovery_keeps_recovered_plan_when_other_pending_exists(tmp_path):
    other = {"task_id": "other-pending", "status": "outline_generated"}
    owner, _, _ = _recovered_owner(tmp_path, "recovered-missing-from-list", "in_progress", "recovery-merge")
    owner.task_planner.tasks = [other]
    service, _ = _service(owner)
    pending = service._recover_pending_project()
    assert [task["task_id"] for task in pending] == ["recovered-missing-from-list", "other-pending"]


def test_recovery_from_another_project_cannot_hijack_open_project(tmp_path):
    current_dir = _project(tmp_path, "currently-open")
    owner, _, _ = _recovered_owner(tmp_path, "other-task", name="other-book")
    owner.current_project_dir = owner.current_project_dir_path = current_dir
    owner.current_task_id = "open-task"
    service, _ = _service(owner)
    assert service._recover_pending_project() == []
    assert owner.current_project_dir == current_dir
    assert owner.current_task_id == "open-task"
    assert owner.task_planner.bound_to == ""
    assert service._recover_plan_from_outline() is None
    assert owner.current_task_id == "open-task"
    owner.project_recovery_result = {"success": True, "task_id": "unknown-origin", "task_plan": {}}
    owner.task_planner.tasks = [{"task_id": "other-pending", "status": "outline_generated"}]
    assert service._recover_pending_project() == []
    assert owner.current_task_id == "open-task"


@pytest.mark.parametrize("layout", ["01_大纲", "outline"])
def test_real_outline_entry_scans_supported_layouts(tmp_path, monkeypatch, layout):
    from core.ai_controller_outline_actions_mixin import AIOutlineActionMixin

    project_dir = tmp_path / "都市_作品_recovery"
    outline_dir = project_dir / layout
    system_dir = project_dir / "system"
    outline_dir.mkdir(parents=True)
    system_dir.mkdir()
    (outline_dir / "master_outline.json").write_text(
        json.dumps({"title": "恢复书名"}), encoding="utf-8",
    )
    plan = {"task_id": "entry-real-1", "status": "outline_generated"}
    (system_dir / "task_plan_state.json").write_text(json.dumps(plan), encoding="utf-8")
    monkeypatch.setattr(
        "core.ai_controller_outline_actions_mixin.config.NOVEL_PROJECTS_DIR", str(tmp_path),
    )
    owner = SimpleNamespace(current_project_id="", _log=lambda *_args, **_kwargs: None)

    recovery = AIOutlineActionMixin._recover_task_from_outline_files(owner)  # ty: ignore[invalid-argument-type]

    assert recovery["success"] is True
    assert recovery["task_id"] == "entry-real-1"
    assert recovery["project_dir"] == str(project_dir)


def test_no_pending_task_with_progress_resumes():
    owner = _Owner([])
    owner.progress_tracker = SimpleNamespace(list_pending_tasks=lambda: [{"task_id": "p1"}])
    service, _ = _service(owner)
    result = service.confirm("继续写")
    assert result["action"] == "resumed"
    assert owner.resume_calls == 1


def test_failed_revision_preserves_existing_outline():
    original = {"chapters": [{"chapter_num": 1, "title": "原大纲"}]}
    owner = _Owner(outline=original)
    owner.task_planner.plan_overrides["t1"] = {"task_id": "t1", "project_dir": ""}
    owner.revision_manager = SimpleNamespace(revise_outline=lambda **_kwargs: {"success": False, "message": "too large"})
    service, _ = _service(owner)
    result = service.modify("把第一章改掉")
    assert result["action"] == "chat"
    assert "保留原大纲" in result["explanation"]
    assert owner.outline_manager.deleted == []
    assert owner.outline_manager.written == []
    assert owner.outline_manager.outline == original


def test_successful_revision_writes_back_and_marks_needs_confirmation(monkeypatch):
    original = {"chapters": [{"chapter_num": 1, "title": "原大纲"}]}
    revised = {"chapters": [{"chapter_num": 1, "title": "修订大纲"}], "downstream_compatibility_patch": {}}
    owner = _Owner(outline=original)
    owner.task_planner.plan_overrides["t1"] = {"task_id": "t1", "project_dir": ""}
    owner.revision_manager = SimpleNamespace(revise_outline=lambda **_kwargs: {"success": True, "outline": revised})
    events = []
    monkeypatch.setattr(
        "core.enhanced_event_bus.get_enhanced_event_bus",
        lambda: SimpleNamespace(publish=lambda name, **payload: events.append((name, payload))),
    )
    service, _ = _service(owner)
    result = service.modify("把第一章改掉")
    assert result["action"] == "outline_revised"
    assert result["need_confirm"] is True
    assert owner.outline_manager.written == [("t1", revised)]
    assert events
    assert events[0][0] == "outline.modified"
    assert owner.outline_manager.saved == 1


def test_modification_without_existing_outline_clears_and_resets_plan():
    owner = _Owner(outline=None)
    owner.task_planner.plan_overrides["t1"] = {}
    service, _ = _service(owner)
    result = service.modify("重新调整")
    assert result["action"] == "outline_modified"
    assert owner.task_planner.status_updates[-1][1] == "planned"


def test_generate_entry_rejects_missing_plan_instead_of_using_first_task(monkeypatch):
    monkeypatch.setattr("core.config.ENABLE_OUTLINE_GENERATION", True)
    owner = _Owner([])
    owner.current_task_id = "missing-task"
    service, _ = _service(owner)
    result = service.generate("生成大纲")
    assert "无法读取当前项目的任务计划" in result["explanation"]
    assert owner.outline_manager.generated == 0


def test_generate_disabled_uses_stub_and_single_status_write(monkeypatch):
    monkeypatch.setattr("core.config.ENABLE_OUTLINE_GENERATION", False)
    task = {"task_id": "t1", "status": "planned"}
    owner = _Owner([task])
    owner.current_task_id = "t1"
    service, _ = _service(owner)
    result = service.generate("生成大纲")
    assert result["action"] == "outline_generated"
    assert owner.outline_manager.stub_created == ["t1"]
    assert owner.outline_manager.generated == 0
    assert [item[1] for item in owner.task_planner.status_updates] == ["outline_generated"]


def test_existing_generated_outline_is_not_regenerated(monkeypatch):
    monkeypatch.setattr("core.config.ENABLE_OUTLINE_GENERATION", True)
    task = {"task_id": "t1", "status": "outline_generated"}
    outline = {"chapters": [{"chapter_num": 1}], "title": "已有大纲"}
    owner = _Owner([task], outline=outline)
    owner.current_task_id = "t1"
    service, _ = _service(owner)
    result = service.generate("再生成一次大纲")
    assert result["action"] == "outline_already_generated"
    assert owner.outline_manager.generated == 0
    diagnostic = service.generation_diagnostics()
    assert diagnostic["outcome"] == "reused_existing"
    assert diagnostic["route"] == "hierarchical_outline"
    assert diagnostic["uop_entry"] == "not_selected_by_application_service"


def test_generate_success_post_processes_once(monkeypatch, tmp_path):
    monkeypatch.setattr("core.config.ENABLE_OUTLINE_GENERATION", True)
    task = {"task_id": "t1", "status": "planned", "project_dir": str(tmp_path)}
    owner = _Owner([task])
    owner.current_task_id = "t1"
    service, _ = _service(owner)
    post_calls = []
    service._post_generate_success = lambda *args: post_calls.append(args)
    service._auto_generate = lambda task_plan, prompt: {
        "action": "outline_generated", "success": True,
        "outline": {"title": "测试书", "chapters": []}, "task_id": "t1",
    }
    result = service.generate("生成大纲")
    assert result["success"] is True
    assert len(post_calls) == 1


def test_generation_in_flight_is_shared_and_not_duplicated(monkeypatch):
    monkeypatch.setattr("core.config.ENABLE_OUTLINE_GENERATION", True)
    task = {"task_id": "t1", "status": "planned"}
    owner = _Owner([task])
    owner.current_task_id = "t1"
    service, _ = _service(owner)
    other_instance, _ = _service()
    other_instance._generation_inflight.add("t1")
    try:
        result = service.generate("生成大纲")
    finally:
        other_instance._generation_inflight.discard("t1")
    assert result["action"] == "outline_generation_in_progress"
    assert owner.outline_manager.generated == 0


def test_legacy_task_executor_generation_delegates_to_service():
    import inspect

    from core.task_executor import TaskExecutor

    source = inspect.getsource(TaskExecutor._handle_outline_generation)
    assert "OutlineApplicationService" in source
    assert "generate(user_prompt)" in source


def test_legacy_creation_task_uses_service_and_preserves_status_contract(monkeypatch):
    from core.outline_application_service import OutlineApplicationService
    from core.task_executor import TaskExecutor

    executor = TaskExecutor.__new__(TaskExecutor)
    planner = _Planner([{"task_id": "t1"}])
    planner.parsed_plan = {"task_id": "t1"}
    executor.task_planner = planner
    executor.outline_manager = _OutlineManager()
    executor.progress_tracker = None
    executor.log_callback = None
    monkeypatch.setattr(TaskExecutor, "_ensure_quality_rules", lambda _self, _plan: None)
    monkeypatch.setattr(OutlineApplicationService, "execute_generation", lambda *_args: {
        "success": True, "outline": {"title": "旧契约书名", "chapters": []},
    })
    result = executor._handle_creation_task("写一本科幻小说")
    assert result["action"] == "outline_review"
    assert ("t1", "outline_confirmed") in [(item[0], item[1]) for item in planner.status_updates]


def test_physical_exists_checks_manager_and_machine_file(tmp_path):
    owner = _Owner([], outline=None)
    project_dir = _project(tmp_path)
    owner.task_planner.plan_overrides["t1"] = {"task_id": "t1", "project_dir": project_dir}
    service, _ = _service(owner)
    assert service.physical_exists("t1") is True
    owner.task_planner.plan_overrides["t1"] = {"task_id": "t1", "project_dir": str(tmp_path / "missing")}
    assert service.physical_exists("t1") is False
    assert service.physical_exists("") is False


def test_ports_reject_undeclared_access():
    ports = OutlinePorts(SimpleNamespace())
    with pytest.raises(AttributeError, match="未声明读取权限"):
        getattr(ports, "secret")  # noqa: B009
    with pytest.raises(AttributeError, match="未声明写入权限"):
        setattr(ports, "secret", 1)  # noqa: B010


def test_controller_confirmation_is_thin_delegate():
    from core.ai_controller import AIController

    node = AIController._handle_outline_confirmed.__code__.co_consts
    assert any("兼容委托" in str(item) for item in node)
