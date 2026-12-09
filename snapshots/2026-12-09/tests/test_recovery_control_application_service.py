"""Task15 恢复、续写范围、中断与关闭幂等契约。"""
from __future__ import annotations

import json
import threading
from types import SimpleNamespace
from typing import Any, cast

from core.recovery_control_application_service import RecoveryControlService


class Planner:
    def __init__(self, plans=None, pending=None, active_id=""):
        self.plans = plans or {}
        self.pending = pending or []
        self.active_id = active_id
        self.get_plan_calls = []

    def get_plan(self, task_id):
        self.get_plan_calls.append(task_id)
        return self.plans.get(task_id, {})

    def list_pending_tasks(self):
        return list(self.pending)

    def get_active_task_id(self, _project_id=None):
        return self.active_id


class Tracker:
    def __init__(self, pending=None, next_chapter=1):
        self.pending = pending or []
        self.next_chapter = next_chapter

    def list_pending_tasks(self):
        return list(self.pending)

    def get_next_chapter(self, task_id):
        return self.next_chapter


class Interruption:
    def __init__(self, active=False, raise_error=False):
        self.active = active
        self.raise_error = raise_error
        self.resume_calls = 0

    def is_active(self):
        if self.raise_error:
            message = "state read failed"
            raise RuntimeError(message)
        return self.active

    def resume_generation(self):
        self.resume_calls += 1
        self.active = False


class Ports:
    def __init__(self):
        self.current_task_id: str | None = "task-current"
        self.current_project_id = "proj-a"
        self.planner = Planner(
            plans={"task-current": {"task_id": "task-current", "status": "in_progress"}},
            active_id="task-active",
        )
        self.tracker = Tracker(next_chapter=1)
        self.interruption = Interruption()
        self.logs = []
        self.last_written = 0
        self.health_result: dict[str, Any] = {"success": True}
        self.health_calls = []

    def log(self, message, level="INFO"):
        self.logs.append((level, message))

    def last_written_chapter(self, project_dir):
        return self.last_written

    def run_health_check(self, task_id, chapter, task_plan=None):
        self.health_calls.append((task_id, chapter, task_plan))
        return self.health_result


def test_active_plan_prefers_existing_current_task_and_stamps_id():
    ports = Ports()
    service = RecoveryControlService(ports)

    task_id, plan = service.get_active_task_plan()

    assert task_id == "task-current"
    assert plan["task_id"] == "task-current"
    assert plan["status"] == "in_progress"
    assert "task-active" not in ports.planner.get_plan_calls


def test_active_plan_falls_back_to_planner_and_reports_missing_plan():
    ports = Ports()
    ports.current_task_id = None
    ports.planner.active_id = "task-missing"
    service = RecoveryControlService(ports)

    task_id, plan = service.get_active_task_plan()

    assert task_id == "task-missing"
    assert plan == {"task_id": "task-missing"}


def test_pending_collection_deduplicates_by_task_id_and_preserves_order():
    ports = Ports()
    ports.planner.pending = [
        {"task_id": "t1", "status": "in_progress"},
        {"task_id": "t2", "status": "planned"},
    ]
    ports.tracker.pending = [
        {"task_id": "t1", "status": "in_progress", "progress": 8},
        {"task_id": "", "status": "unknown"},
    ]
    service = RecoveryControlService(ports)

    pending = service.collect_pending()

    assert [item["task_id"] for item in pending] == ["t1", "t2"]
    assert pending[0] == {"task_id": "t1", "status": "in_progress"}


def test_pending_collection_prefers_current_task_over_newer_plan():
    ports = Ports()
    ports.planner.pending = [
        {"task_id": "newer-other", "status": "in_progress"},
        {"task_id": "task-current", "status": "in_progress"},
    ]
    service = RecoveryControlService(ports)
    pending = service.collect_pending()
    assert [item["task_id"] for item in pending] == ["task-current", "newer-other"]


def test_next_chapter_prefers_tracker_failed_backoff_over_filesystem():
    ports = Ports()
    ports.tracker.next_chapter = 7
    ports.last_written = 12
    service = RecoveryControlService(ports)

    assert service.next_chapter({"project_dir": "p"}, "t1") == 7
    assert ports.logs == []


def test_next_chapter_uses_filesystem_only_when_tracker_returns_one():
    ports = Ports()
    ports.last_written = 12
    service = RecoveryControlService(ports)

    assert service.next_chapter({"project_dir": "p"}, "t1") == 13
    assert any("文件系统扫描" in message for _, message in ports.logs)


def test_resume_range_honours_explicit_batch_and_total_chapters():
    service = RecoveryControlService(Ports())
    plan = {"total_chapters": 10}

    assert service.resume_range("继续，生成5章", plan, 8) == (8, 10)
    assert service.resume_range("继续", plan, 8) == (8, 8)
    assert service.resume_range("生成0章", plan, 3) == (3, 3)


def test_interruption_returns_paused_result_and_read_errors_do_not_block():
    ports = Ports()
    ports.interruption = Interruption(active=True)
    service = RecoveryControlService(ports)

    blocked = service.interruption_result("t1", 9)
    assert blocked == {
        "action": "chat",
        "explanation": "🛑 用户中断请求已被接收，继续生成已安全终止。",
        "task_id": "t1",
        "status": "paused",
        "interrupted_at": 9,
    }

    ports.interruption = Interruption(raise_error=True)
    assert service.interruption_result("t1", 9) is None
    assert any("中断状态检查异常" in message for _, message in ports.logs)


def test_health_gate_blocks_only_failed_check():
    ports = Ports()
    service = RecoveryControlService(ports)
    plan = {"total_chapters": 30}

    assert service.health_gate("t1", 11, plan) is None
    assert ports.health_calls == [("t1", 10, plan)]

    ports.health_result = {"success": False, "error": "outline missing"}
    blocked = service.health_gate("t1", 11, plan)
    assert blocked is not None
    assert blocked["status"] == "blocked"
    assert "outline missing" in blocked["explanation"]


def test_explicit_chat_resume_clears_previous_stop_before_interrupt_gate():
    ports = Ports()
    ports.interruption = Interruption(active=True)
    ports.last_written = 4
    service = RecoveryControlService(ports)

    plan = {"task_id": "t1", "status": "in_progress", "project_dir": "p", "total_chapters": 10}
    decision = service.prepare_resume("继续写作", plan, "t1")

    assert ports.interruption.resume_calls == 1
    assert decision["generate"] is True
    assert decision["next_chapter"] == 5


def test_prepare_resume_returns_single_decision_without_duplicate_checks():
    ports = Ports()
    ports.last_written = 4
    service = RecoveryControlService(ports)

    decision = service.prepare_resume("继续", {"project_dir": "p", "total_chapters": 20}, "t1")

    assert decision == {
        "generate": True, "task_id": "t1", "next_chapter": 5, "end_chapter": 5,
    }


def test_controller_resume_uses_one_decision_and_preserves_force_overwrite():
    from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin

    plan = {
        "task_id": "t1", "status": "in_progress", "project_dir": "p",
        "total_chapters": 20,
    }

    class ResumeHost(AIChapterActionHandlerMixin):
        def __init__(self):
            self.task_planner = Planner(pending=[plan])
            self.progress_tracker = Tracker(next_chapter=6)
            self.interruption_handler = Interruption()
            self.current_task_id = "t1"
            self.outline_manager = SimpleNamespace(get_outline=lambda task_id: {"chapters": [1]})
            self.generated = []
            self.logs = []

        def _log(self, message, level="INFO"):
            self.logs.append(message)

        def _get_last_generated_chapter(self, task_plan):
            return getattr(self, "written", 5)

        def _run_health_check(self, *_args, **_kwargs):
            return {"success": True}

        def _safe_int(self, value, default=0):
            try:
                return int(value)
            except (TypeError, ValueError):
                return default

        def _generate_chapters_batch(self, task_plan, start_chapter, end_chapter, force_overwrite=False):
            self.generated.append((start_chapter, end_chapter, force_overwrite))
            self.progress_tracker.next_chapter = end_chapter + 1
            self.written = end_chapter
            return {"action": "chat", "explanation": "started"}

    host = ResumeHost()
    first = host._handle_resume_task("继续生成3章", force_overwrite=True)
    second = host._handle_resume_task("继续生成3章", force_overwrite=True)

    assert first["explanation"] == second["explanation"] == "started"
    assert host.generated == [(6, 8, True), (9, 11, True)]


def _resume_host(status="in_progress", outline=None):
    from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin

    plan = {"task_id": "t1", "status": status, "total_chapters": 10}

    class Host(AIChapterActionHandlerMixin):
        def __init__(self):
            self.task_planner = Planner(pending=[plan] if status != "none" else [])
            self.progress_tracker = Tracker(next_chapter=1)
            self.interruption_handler = Interruption()
            self.current_task_id = "t1"
            self.outline_manager = SimpleNamespace(get_outline=lambda task_id: outline)
            self.generated = []
            self.outline_requests = 0

        def _log(self, message, level="INFO"):
            pass

        def _safe_int(self, value, default=0):
            return value or default

        @staticmethod
        def _explicit_chapter_range(kwargs: dict[str, Any]) -> tuple[int | None, int | None, str]:
            del kwargs
            return None, None, ""

        def _handle_outline_generation(self, _prompt):
            self.outline_requests += 1
            return {"action": "outline_generation", "status": "requested"}

        def _generate_chapters_batch(self, task_plan, start, end, force_overwrite=False):
            self.generated.append((start, end))
            return {"action": "chat", "status": "started"}

    return Host()


def test_directory_and_outline_recovery_support_task_plans_store(tmp_path, monkeypatch):
    from core.ai_controller_outline_actions_mixin import AIOutlineActionMixin

    project = tmp_path / "new-layout-book"
    plans_dir = project / "system" / "task_plans"
    outline_dir = project / "01_大纲"
    plans_dir.mkdir(parents=True)
    outline_dir.mkdir()
    plan = {"task_id": "new-store-task", "status": "in_progress", "project_dir": str(project)}
    (plans_dir / "new-store-task.json").write_text(json.dumps(plan), encoding="utf-8")
    (outline_dir / "master_outline.json").write_text(json.dumps({"title": "新书"}), encoding="utf-8")
    monkeypatch.setattr("core.ai_controller_outline_actions_mixin.config.NOVEL_PROJECTS_DIR", str(tmp_path))
    owner = SimpleNamespace(current_project_id="", _log=lambda *_args, **_kwargs: None)

    recovered = AIOutlineActionMixin._recover_task_from_project_directory(owner)  # ty: ignore[invalid-argument-type]
    from core.ai_controller_outline_actions_mixin import AIOutlineActionMixin as OutlineMixin
    from core.ai_controller_recovery_support import iter_task_plan_paths
    paths = list(iter_task_plan_paths(str(project)))
    assert recovered["success"] is True
    assert recovered["task_id"] == "new-store-task"
    assert any(path.endswith("new-store-task.json") for path in paths)
    hit = OutlineMixin._recover_task_from_outline_files(owner)  # ty: ignore[invalid-argument-type]
    assert hit["success"] is True
    assert hit["task_id"] == "new-store-task"


def test_resume_without_pending_task_returns_explicit_not_found():
    host = _resume_host(status="none")
    result = host._handle_resume_task("继续")
    assert "未找到未完成的任务" in result["explanation"]
    assert host.generated == []


def test_resume_without_outline_routes_to_outline_generation():
    host = _resume_host(outline=None)
    result = host._handle_resume_task("继续")
    assert result["action"] == "outline_generation"
    assert host.outline_requests == 1
    assert host.generated == []


def test_resume_without_outline_manager_blocks_instead_of_regenerating():
    host = _resume_host(outline={"chapters": [1]})
    del host.outline_manager
    result = host._handle_resume_task("继续")
    assert result["status"] == "outline_unavailable"
    assert host.outline_requests == 0
    assert host.generated == []


def test_outline_pending_confirmation_resumes_first_chapter_without_reconfirm_gate():
    host = _resume_host(status="outline_generated", outline={"chapters": [1]})
    result = host._handle_resume_task("继续")
    assert result["status"] == "started"
    assert host.generated == [(1, 1)]


def test_resume_unknown_status_returns_explicit_blocked_message():
    host = _resume_host(status="teleporting", outline={"chapters": [1]})
    result = host._handle_resume_task("继续")
    assert "任务状态异常：teleporting" in result["explanation"]
    assert host.generated == []


def test_gui_stop_keeps_interruption_active_until_explicit_resume():
    from core.gui import CompleteAssistantGUI

    class Handler:
        def __init__(self):
            self.is_interrupted = False
            self.interruption_type = None
            self.cleared = 0

        def send_interrupt_signal(self, signal_type):
            assert signal_type == "stop"
            self.is_interrupted = True
            self.interruption_type = "stop"

        def clear_interruption_state(self):
            self.cleared += 1
            self.is_interrupted = False
            self.interruption_type = None

    class Host:
        def __init__(self):
            self.ai_controller = SimpleNamespace(interruption_handler=Handler())
            self.logs = []
            self.statuses = []

        def add_log(self, message):
            self.logs.append(message)

        def _update_generation_status(self, status):
            self.statuses.append(status)

        def _set_control_buttons(self, state):
            self.statuses.append(state)

    host = Host()
    CompleteAssistantGUI.stop_generation(cast(Any, host))

    handler = host.ai_controller.interruption_handler
    assert handler.is_interrupted is True
    assert handler.interruption_type == "stop"
    assert handler.cleared == 0
    assert host.statuses == ["stopped", "stopped"]


def test_interrupt_signal_is_immediate_and_resume_removes_pending_signal(tmp_path):
    from core.interruption_handler import InterruptionHandler

    handler = InterruptionHandler(log_callback=lambda *_: None, project_id="signal-test")
    handler.enabled = True
    handler.log_dir = str(tmp_path)
    handler.state_file = str(tmp_path / "state.json")

    handler.send_interrupt_signal("stop")
    assert handler.is_active() is True
    assert handler.interruption_type == "stop"
    assert (tmp_path / "interrupt_signal.json").is_file()

    handler.resume_generation()
    assert handler.is_active() is False
    assert not (tmp_path / "interrupt_signal.json").exists()

    handler.send_interrupt_signal("pause")
    handler.clear_interruption_state()
    assert not (tmp_path / "interrupt_signal.json").exists()


def test_batch_loop_stops_before_next_chapter_when_stop_signal_arrives():
    from core.ai_controller_helpers import AIControllerHelperMixin

    class BatchHost(AIControllerHelperMixin):
        def __init__(self):
            self.task_id = "t1"
            self.task_plan = {"task_id": "t1", "project_dir": "p", "total_chapters": 5}
            self.current_task_id = "t1"
            self.interruption_handler = Interruption()
            self.generated = []
            self.logs = []

        def _log(self, message, level="INFO", *_args, **_kwargs):
            self.logs.append(message)

        def _gcb_book_run_enabled(self, task_plan, force_overwrite):
            return False

        def _gcb_arc_route(self, *_args, **_kwargs):
            return None

        def _gcb_ensure_project_dir(self, task_id, task_plan):
            return "p"

        def _gcb_skip_or_delete_existing(self, *_args, **_kwargs):
            return False

        def _gcb_periodic_health(self, *_args, **_kwargs):
            return None

        def _gcb_generate_and_inspect(self, task_id, chap_num, task_plan, *, explicit_rewrite=False):
            del task_id, task_plan, explicit_rewrite
            self.generated.append(chap_num)
            self.interruption_handler.active = True
            return {"result": {"success": True}}

        def _gcb_macro_and_finalize(self, *_args, **_kwargs):
            return {"action": "chat", "status": "completed"}

        def _set_task_status(self, status):
            self.task_plan["status"] = status

        def _set_creation_allowed(self, allowed, _reason=""):
            self.creation_allowed = allowed

    host = BatchHost()
    result = host._generate_chapters_batch(host.task_plan, 1, 3)

    assert result["status"] == "paused", result
    assert result["interrupted_at"] == 2
    assert host.generated == [1]
    assert host.task_plan["status"] == "paused"


def test_shutdown_manager_runs_callbacks_once_for_concurrent_duplicate_calls():
    from core.shutdown_manager import ShutdownManager

    manager = ShutdownManager()
    manager.clear()
    count = []
    lock = threading.Lock()

    def callback():
        with lock:
            count.append(1)

    manager.register_shutdown("once", callback, priority=1)
    results = []
    threads = [threading.Thread(target=lambda: results.append(manager.run_shutdown())) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=5)

    assert count == [1]
    assert len(results) == 2
    assert all(len(items) == 1 and items[0]["success"] for items in results)


def test_interruption_resume_preserves_pending_modification_and_restores_state(tmp_path):
    from core.interruption_handler import InterruptionHandler

    handler = InterruptionHandler(log_callback=lambda *_: None, project_id="resume-test")
    handler.log_dir = str(tmp_path)
    handler.state_file = str(tmp_path / "state.json")
    handler.is_interrupted = True
    handler.interruption_type = "modify"
    handler.pending_modification = {"name": "主角"}
    handler._save_state()

    snapshot = handler.resume_generation()
    assert snapshot["interruption_type"] == "modify"
    assert handler.is_active() is False
    assert handler.pending_modification == {"name": "主角"}

    restored = InterruptionHandler(log_callback=lambda *_: None, project_id="resume-test")
    restored.log_dir = str(tmp_path)
    restored.state_file = str(tmp_path / "state.json")
    restored.load_state()
    assert restored.is_active() is False
    assert restored.pending_modification == {"name": "主角"}
