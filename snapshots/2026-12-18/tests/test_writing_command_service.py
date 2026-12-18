"""统一写作命令服务：注册、确认、前置条件、结果与诊断脱敏。"""
from __future__ import annotations

import json

from core.writing_command_service import (
    CommandRequest,
    WritingCommandService,
    sanitize_diagnostic,
)


class Projects:
    def __init__(self, current=None, projects=None):
        self.current = current
        self.projects = projects or ([current] if current else [])
        self.switches = []

    def get_project(self, project_id="", project_dir=""):
        if project_dir:
            return next((p for p in self.projects if str(p.path) == str(project_dir)), None)
        if project_id:
            return next((p for p in self.projects if p.project_id == project_id), None)
        return self.current

    def list_projects(self, include_tests=False):
        return list(self.projects)

    def switch(self, project):
        self.switches.append(project)
        self.current = project


class Gate:
    def __init__(self, busy=False):
        self.busy = busy
        self.acquired = []
        self.released = []

    def acquire(self, project_dir, **kwargs):
        if self.busy:
            from core.writing_operation_lease import ProjectBusyError

            raise ProjectBusyError("busy", {"owner": "other"})
        gate = self
        lease = type("Lease", (), {"release": lambda _lease: gate.released.append(project_dir)})()
        self.acquired.append(project_dir)
        return lease


def _project(tmp_path, pid="p1"):
    path = tmp_path / f"作品_{pid}"
    path.mkdir()
    return type("Project", (), {
        "project_id": pid, "path": path, "name": "测试书", "task_id": "task-1",
        "to_dict": lambda self: {"project_id": pid, "path": str(path), "name": "测试书"},
    })()


def _service(tmp_path, project=None, handlers=None, gate=None):
    project = project or _project(tmp_path)
    projects = Projects(project)
    calls = []

    def audit(ctx, request):
        return {"status": "partial", "checks": {"facts": {"status": "executed"}}}

    def export(ctx, request):
        return {"success": True, "complete": False, "exported": [1], "missing": [2], "failed": []}

    def stop(ctx, request):
        return {"status": "stopping", "run_id": "run-1"}

    handlers = handlers or {"audit.full": audit, "book.export": export, "task.stop": stop}
    service = WritingCommandService(
        project_service=projects,
        operation_gate=gate,
        handlers=handlers,
        version="1.36.01",
        log_path=tmp_path / "logs" / "app.log",
    )
    return service, projects, calls


def test_registry_has_no_orphan_and_unknown_command_is_visible(tmp_path):
    service, _, _ = _service(tmp_path)
    for descriptor in service.list_commands():
        assert callable(descriptor.handler) or descriptor.handler is None
        assert descriptor.id
    result = service.execute(CommandRequest(command_id="unknown.command"))
    assert result.ok is False
    assert result.status == "unknown_command"
    assert result.next_actions


def test_invalid_project_spec_is_failure_not_accepted(tmp_path):
    service, _projects, _ = _service(tmp_path)

    result = service._normalize_success("project.new", {
        "action": "chat", "status": "invalid_spec",
        "explanation": "至少填写书名或一句话故事。",
    })

    assert result.ok is False
    assert result.status == "invalid_spec"
    assert result.message == "至少填写书名或一句话故事。"


def test_audit_and_export_use_same_result_for_chat_and_button(tmp_path):
    service, _, _ = _service(tmp_path)
    audit = service.execute(CommandRequest(command_id="audit.full", source="chat"))
    assert audit.ok is True
    assert audit.data["status"] == "partial"
    export = service.execute(CommandRequest(command_id="book.export", source="button", confirmed=True))
    assert export.ok is True
    assert export.status == "partial"
    assert "缺失" in export.message or "partial" in export.message
    assert export.next_actions


def test_dangerous_export_requires_confirmation_and_no_handler_call(tmp_path):
    calls = []

    def export(ctx, request):
        calls.append(request)
        return {"success": True, "complete": True}

    service, _, _ = _service(tmp_path, handlers={"book.export": export})
    pending = service.execute(CommandRequest(command_id="book.export"))
    assert pending.status == "confirmation_required"
    assert calls == []
    confirmed = service.execute(CommandRequest(command_id="book.export", confirmed=True))
    assert confirmed.ok is True
    assert len(calls) == 1


def test_write_command_busy_returns_current_operation_without_handler(tmp_path):
    gate = Gate(busy=True)
    service, _, _ = _service(tmp_path, gate=gate)
    result = service.execute(CommandRequest(command_id="writing.full", confirmed=True))
    assert result.ok is False
    assert result.status == "busy"
    assert result.data["current"]["owner"] == "other"
    assert result.next_actions


def test_stop_is_control_command_and_does_not_take_busy_write_lock(tmp_path):
    gate = Gate(busy=True)
    service, _, _ = _service(tmp_path, gate=gate)
    result = service.execute(CommandRequest(command_id="task.stop", confirmed=True))
    assert result.status == "stopping"
    assert gate.acquired == []


def test_no_project_returns_selection_action(tmp_path):
    projects = Projects(None, [])
    service = WritingCommandService(
        project_service=projects, handlers={}, version="1", log_path=tmp_path / "log",
    )
    result = service.execute(CommandRequest(command_id="audit.full"))
    assert result.status == "project_required"
    assert "project.list" in result.next_actions[0]["command_id"]


def test_explicit_missing_project_is_not_reported_as_missing_selection(tmp_path):
    service, _, _ = _service(tmp_path)

    result = service.execute(CommandRequest(
        command_id="book.export", project_id="missing-project", confirmed=True,
    ))

    assert result.ok is False
    assert result.status == "project_not_found"
    assert "missing-project" in result.message
    assert result.next_actions[0]["command_id"] == "project.list"


def test_project_switch_resolves_unique_project_and_updates_context(tmp_path):
    current = _project(tmp_path, "p1")
    target = _project(tmp_path, "p2")
    service, projects, _ = _service(tmp_path, project=current)
    projects.projects = [current, target]
    result = service.execute(CommandRequest(command_id="project.switch", project_id="p2"))
    assert result.ok is True
    assert projects.current is target
    assert projects.switches == [target]


def test_project_switch_resolves_explicit_directory_without_current_project(tmp_path):
    target = _project(tmp_path, "p-dir")
    service, projects, _ = _service(tmp_path, project=target)
    projects.current = None

    result = service.execute(CommandRequest(
        command_id="project.switch", project_dir=str(target.path),
    ))

    assert result.ok is True
    assert result.status == "switched"
    assert projects.switches == [target]


def test_switch_persistence_failure_restores_previous_project(tmp_path):
    current = _project(tmp_path, "p-old")
    target = _project(tmp_path, "p-new")
    service, projects, _ = _service(tmp_path, project=current)
    projects.projects = [current, target]

    def fail_switch(_project):
        raise OSError("workspace read-only")

    projects.switch = fail_switch
    result = service.execute(CommandRequest(command_id="project.switch", project_id="p-new"))

    assert result.ok is False
    assert result.status == "switch_failed"
    assert "workspace read-only" in result.message
    assert service._current_project is current


def test_explicit_project_is_bound_before_write_handler(tmp_path):
    current = _project(tmp_path, "p1")
    target = _project(tmp_path, "p2")
    switched = []

    def switcher(**kwargs):
        switched.append(kwargs)
        return {"ok": True}

    service, projects, _ = _service(tmp_path, project=current)
    projects.projects = [current, target]
    service.project_switcher = switcher
    seen = []

    def write_handler(ctx, request):
        seen.append(ctx["project"].project_id)
        return {"status": "accepted"}

    service.register_handler("writing.next", write_handler)
    result = service.execute(CommandRequest(
        command_id="writing.next", project_id="p2", confirmed=True,
    ))
    assert result.ok is True
    assert switched == [{"project_id": "p2", "project_dir": str(target.path)}]
    assert seen == ["p2"]


def test_nested_controller_export_and_audit_keep_partial_status(tmp_path):
    service, _, _ = _service(tmp_path, handlers={
        "book.export": lambda *_args: {
            "export": {"success": True, "complete": False, "missing": [2], "failed": []},
            "output_dir": "batch-1",
        },
        "audit.full": lambda *_args: {
            "audit": {"status": "partial", "checks": {"facts": {"status": "skipped"}}},
            "report_paths": {"markdown": "audit/report.md"},
        },
    })
    exported = service.execute(CommandRequest(command_id="book.export", confirmed=True))
    assert exported.ok is True and exported.status == "partial"
    audited = service.execute(CommandRequest(command_id="audit.full"))
    assert audited.status == "partial"
    assert audited.data["report_paths"]["markdown"] == "audit/report.md"
    assert audited.data["audit"]["status"] == "partial"


def test_handler_failure_status_is_not_reported_as_accepted(tmp_path):
    service, _, _ = _service(tmp_path, handlers={
        "writing.next": lambda *_args: {"status": "range_exceeds_plan", "message": "越界"},
    })
    result = service.execute(CommandRequest(command_id="writing.next", confirmed=True))
    assert result.ok is False and result.status == "range_exceeds_plan"


def test_task_not_found_chat_result_is_not_reported_as_accepted(tmp_path):
    service, _, _ = _service(tmp_path, handlers={
        "task.resume": lambda *_args: {
            "action": "chat", "explanation": "❌ 未找到未完成的任务",
        },
    })
    result = service.execute(CommandRequest(command_id="task.resume", confirmed=True))
    assert result.ok is False
    assert result.status == "task_not_found"
    assert "未找到未完成的任务" in result.message


def test_existing_directory_in_project_selector_is_passed_as_project_dir(tmp_path):
    current = _project(tmp_path, "p1")
    target = _project(tmp_path, "p2")
    service, projects, _ = _service(tmp_path, project=current)
    projects.projects = [current, target]
    selected = service._resolve_project(CommandRequest(
        command_id="results.show", project_id=str(target.path),
    ))
    assert selected is target


def test_add_directory_registers_without_existing_current_project(tmp_path):
    directory = tmp_path / "external-book"
    directory.mkdir()
    service, projects, _ = _service(tmp_path)
    projects.current = None
    projects.add_registered_project = lambda path: {"registered": str(path)}
    projects.get_project = lambda project_id="", project_dir="": _project(tmp_path, "ext")
    result = service.execute(CommandRequest(
        command_id="project.add_directory", project_dir=str(directory), confirmed=True,
    ))
    assert result.ok is True and result.status == "directory_added"
    assert result.data["project"]["project_id"] == "ext"


def test_project_repair_preview_then_confirmed_apply(tmp_path):
    service, projects, _ = _service(tmp_path)
    calls = []
    preview = {
        "status": "preview", "requires_confirmation": True,
        "plan_path": str(projects.current.path / "system" / "task_plans" / "task-1.json"),
        "original_sha256": "abc", "selected_dir": str(projects.current.path),
    }

    def plan_repair(**kwargs):
        calls.append(("preview", kwargs))
        return preview

    def apply_repair(value, *, confirmed):
        calls.append(("apply", confirmed, value is preview))
        return {"status": "applied", "changed": True, "backup": "backup.json"}

    projects.plan_path_repair = plan_repair
    projects.apply_path_repair = apply_repair
    args = {
        "task_id": "task-1", "stale_project_dir": "D:/missing/old",
        "selected_dir": str(projects.current.path), "project_id": "p1",
    }
    shown = service.execute(CommandRequest(command_id="project.repair", args=args))
    assert shown.status == "repair_preview" and shown.ok is True
    assert shown.data["preview"]["plan_path"] == preview["plan_path"]
    assert calls == [("preview", {
        "task_id": "task-1", "stale_project_dir": "D:/missing/old",
        "project_id": "p1", "selected_dir": str(projects.current.path),
        "plan_path": "",
    })]

    pending = service.execute(CommandRequest(
        command_id="project.repair", args={**args, "apply": True, "preview": preview},
    ))
    assert pending.status == "confirmation_required"
    assert [call[0] for call in calls] == ["preview"]

    applied = service.execute(CommandRequest(
        command_id="project.repair", confirmed=True,
        args={**args, "apply": True, "preview": preview},
    ))
    assert applied.status == "repair_applied" and applied.ok is True
    assert calls[-1] == ("apply", True, True)


def test_task_project_mismatch_blocks_before_binding_or_write(tmp_path):
    current = _project(tmp_path, "p1")
    target = _project(tmp_path, "p2")
    service, projects, _ = _service(tmp_path, project=current)
    projects.projects = [current, target]
    calls = []
    service.project_switcher = lambda **_kwargs: calls.append("switch")
    service.register_handler("writing.next", lambda *_args: calls.append("write"))
    result = service.execute(CommandRequest(
        command_id="writing.next", project_id="p2", task_id="wrong-task", confirmed=True,
    ))
    assert result.status == "task_project_mismatch"
    assert calls == []


def test_failed_explicit_project_binding_blocks_write_handler(tmp_path):
    current = _project(tmp_path, "p1")
    target = _project(tmp_path, "p2")
    service, projects, _ = _service(tmp_path, project=current)
    projects.projects = [current, target]
    calls = []
    service.project_switcher = lambda **kwargs: {
        "ok": False, "status": "active_run_conflict", "message": "先停止",
    }
    service.register_handler("writing.next", lambda *_args: calls.append("generated"))
    result = service.execute(CommandRequest(
        command_id="writing.next", project_id="p2", confirmed=True,
    ))
    assert result.status == "active_run_conflict"
    assert calls == []


def test_project_list_is_built_in_and_switch_uses_current_project_lock(tmp_path):
    gate = Gate()
    service, projects, _ = _service(tmp_path, gate=gate)
    original_path = projects.current.path
    listed = service.execute(CommandRequest(command_id="project.list"))
    assert listed.ok is True
    assert listed.data["projects"]
    switched = service.execute(CommandRequest(command_id="project.switch", project_id="p1", confirmed=True))
    assert switched.ok is True
    assert gate.acquired == [original_path]


def test_plan_migration_requires_confirmation_and_records_report(tmp_path):
    service, _, _ = _service(tmp_path)
    reports = []
    service.project_service.migrate_global_plans = lambda: reports.append("ran") or {
        "summary": {"copied": 1, "conflicts": 0, "pending_assignment": 0},
        "report_path": str(tmp_path / "migration.json"),
    }
    preview = service.execute(CommandRequest(command_id="project.migrate_plans"))
    assert preview.status == "confirmation_required"
    assert reports == []

    result = service.execute(CommandRequest(command_id="project.migrate_plans", confirmed=True))
    assert result.ok is True
    assert result.data["summary"]["copied"] == 1
    assert result.data["migration_report_path"].endswith("migration.json")
    assert service.diagnostic()["migration_report_path"].endswith("migration.json")


def test_diagnostic_command_has_payload_and_no_dead_handler(tmp_path):
    service, _, _ = _service(tmp_path)
    result = service.execute(CommandRequest(command_id="diagnostic.copy"))
    assert result.ok is True
    assert result.data["diagnostic"]["version"] == "1.36.01"


def test_diagnostic_is_traceable_and_redacts_secrets_and_body(tmp_path):
    service, _, _ = _service(tmp_path)
    service.execute(CommandRequest(command_id="audit.full", source="chat"))
    diagnostic = service.diagnostic()
    payload = json.dumps(diagnostic, ensure_ascii=False)
    assert diagnostic["version"] == "1.36.01"
    assert diagnostic["project_id"] == "p1"
    assert diagnostic["action"] == "audit.full"
    assert "plans_dir" in diagnostic
    assert "provider" in diagnostic
    assert "Authorization" not in payload
    assert sanitize_diagnostic({
        "api_key": "sk-secret", "Authorization": "Bearer abc",
        "cookie": "session=secret", "text": "正文" * 100,
        "nested": {"token": "xyz", "error": "Bearer abc failed"},
    })["nested"]["error"].find("abc") == -1
