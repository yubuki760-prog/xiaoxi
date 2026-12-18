"""控制器写作入口薄适配：真实 mixin 方法、项目切换、命令与 BookRun。"""
from __future__ import annotations

import json
from pathlib import Path

from core.ai_controller_writing_entry_mixin import AIWritingEntryMixin
from core.book_run import BookRunStore


class PSM:
    def __init__(self, pid):
        self.pid = pid
        self.infos = []

    def set_project_info(self, **kwargs):
        self.infos.append(kwargs)
        if kwargs.get("project_id"):
            self.pid = kwargs["project_id"]

    def get_project_id(self):
        return self.pid

    def detach_project_context(self):
        self.infos.append({"detached": True})
        self.pid = ""


class Planner:
    def __init__(self, root):
        self.project_dir = str(root)
        self.plans_dir = str(root / "system" / "task_plans")
        self.binds = []

    def bind_project(self, path):
        self.binds.append(path)
        self.project_dir = str(path)
        self.plans_dir = str(Path(path) / "system" / "task_plans")

    def unbind_project(self):
        self.project_dir = ""
        self.plans_dir = ""


class Reuse:
    def __init__(self):
        self.current = None

    def set_current_project(self, pid, directory, name):
        self.current = (pid, directory, name)


class Context:
    def __init__(self):
        self.project_dir = ""
        self.cleared = []

    def set_project_dir(self, path):
        self.project_dir = path

    def clear_context_cache(self, task_id):
        self.cleared.append(task_id)


class Host(AIWritingEntryMixin):
    def __init__(self, root, projects):
        self.project_root = root
        self._writing_project_service_instance = None
        self.project_state = PSM("p1")
        self.current_project_id = "p1"
        self.current_task_id = "task-1"
        self.current_task_status = "in_progress"
        self.task_planner = Planner(projects[0])
        self.project_reuse_manager = Reuse()
        self.context_builder = Context()
        self.outline_manager = None
        self.chapter_generator = None
        self.current_book_run_id = ""
        self._pending_writing_plan = {"old": True}
        self._pending_final_spec = {"old": True}
        self.current_intent_params = {"old": True}
        self._projects = projects

    def _current_book_project_dir(self):
        return str(self.task_planner.project_dir)


def _project(root, pid, title):
    path = root / f"作品_{pid}"
    (path / "system" / "task_plans").mkdir(parents=True)
    (path / "system" / "project_state.json").write_text(
        json.dumps({"project_id": pid, "project_dir": str(path), "title": title}), encoding="utf-8"
    )
    (path / "system" / "task_plans" / f"task-{pid}.json").write_text(
        json.dumps({"task_id": f"task-{pid}", "project_id": pid, "title": title, "status": "in_progress"}),
        encoding="utf-8",
    )
    return path


def _host(tmp_path):
    root = tmp_path / "app"
    root.mkdir()
    novels = root / "novel_projects"
    novels.mkdir()
    paths = [_project(novels, "p1", "第一本"), _project(novels, "p2", "第二本")]
    host = Host(root, paths)
    return host, paths


def test_switch_project_syncs_all_context_and_clears_old_intents(tmp_path):
    host, paths = _host(tmp_path)
    result = host.switch_writing_project(project_id="p2")
    assert result["ok"] is True
    assert Path(host.task_planner.project_dir) == paths[1]
    assert host.task_planner.binds == [paths[1]]
    assert host.current_project_id == "p2"
    assert host.current_task_id == "task-p2"
    assert host.project_reuse_manager.current[0] == "p2"
    assert host.context_builder.project_dir == str(paths[1])
    assert host._pending_writing_plan is None
    assert host._pending_final_spec is None
    assert host.current_intent_params == {}
    assert host._writing_project_service().load_workspace()["last_formal_project_id"] == "p2"


def test_startup_restores_only_last_formal_project(tmp_path):
    host, paths = _host(tmp_path)
    host.switch_writing_project(project_id="p2")
    host.current_project_id = ""
    host.task_planner.project_dir = str(paths[0])
    result = host.restore_formal_project_on_startup()
    assert result["status"] == "restored"
    assert host.current_project_id == "p2"
    assert Path(host.task_planner.project_dir) == paths[1]


def test_startup_does_not_restore_test_project_selection(tmp_path):
    host, paths = _host(tmp_path)
    workspace = host._writing_project_service().load_workspace()
    workspace.update({
        "last_formal_project_id": "",
        "last_project_dir": str(paths[0]),
    })
    host._writing_project_service().save_workspace(workspace)
    host.current_project_id = ""
    result = host.restore_formal_project_on_startup()
    assert result["status"] == "no_formal_selection"
    assert host.current_project_id == ""


def test_full_generation_explicit_end_reaches_batch_without_forced_start(tmp_path):
    host, _paths = _host(tmp_path)
    calls = []
    host._handle_batch_generation = lambda prompt, **kwargs: calls.append((prompt, kwargs)) or {"status": "accepted"}
    host._handle_full_book_generation = None
    result = host.execute_writing_command(
        "writing.full", confirmed=True,
        end=40, requested_end=40,
    )
    assert result["ok"] is True
    assert "start" not in calls[0][1]
    assert calls[0][1]["end"] == 40


def test_startup_restores_project_before_learning_and_bookrun_recovery():
    source = (Path(__file__).resolve().parents[1] / "core" / "ai_controller.py").read_text(encoding="utf-8")
    startup = source[source.index("def startup("):source.index("def _record_failure") if "def _record_failure" in source[source.index("def startup("):] else len(source)]
    restore = startup.index("restore_formal_project_on_startup()")
    learning = startup.index("full_startup_scan(")
    recovery = startup.index("_resume_book_runs_on_startup()")
    assert restore < learning < recovery


def test_command_service_uses_real_controller_handlers_and_confirmation(tmp_path):
    host, _ = _host(tmp_path)
    calls = []
    host._handle_full_book_audit = lambda: calls.append("audit") or {"status": "partial", "checks": {}}
    denied = host.execute_writing_command("audit.full")
    assert denied["ok"] is True
    assert calls == ["audit"]
    stop = host.execute_writing_command("task.stop")
    assert stop["status"] == "confirmation_required"


def test_switch_rejects_active_bookrun_even_without_operation_gate(tmp_path):
    host, paths = _host(tmp_path)
    store = BookRunStore(paths[0])
    store.create(
        task_id="task-p1", start_chapter=1, end_chapter=2,
        total_chapters=2, run_id="run-active", metadata={"project_dir": str(paths[0])},
    )
    result = host.switch_writing_project(project_id="p2")
    assert result["status"] == "active_run_conflict"
    assert host.current_project_id == "p1"


def test_switch_does_not_let_completed_operation_hide_active_bookrun(tmp_path):
    host, paths = _host(tmp_path)
    host._active_project_operation = lambda _dir: {"status": "completed"}
    store = BookRunStore(paths[0])
    store.create(
        task_id="task-p1", start_chapter=1, end_chapter=2,
        total_chapters=2, run_id="run-active", metadata={"project_dir": str(paths[0])},
    )
    result = host.switch_writing_project(project_id="p2")
    assert result["status"] == "active_run_conflict"
    assert result["current"]["run_id"] == "run-active"
    assert host.current_project_id == "p1"


def test_command_switch_calls_controller_full_context_switch(tmp_path):
    host, _ = _host(tmp_path)
    host._handle_full_book_audit = lambda: {"status": "complete"}
    result = host.execute_writing_command("project.switch", project_id="p2", confirmed=True)
    assert result["ok"] is True
    assert host.current_project_id == "p2"


def test_stop_and_manual_resume_use_bookrun_store(tmp_path):
    host, paths = _host(tmp_path)
    store = BookRunStore(paths[0])
    run = store.create(
        task_id="task-p1", start_chapter=1, end_chapter=2,
        total_chapters=2, run_id="run-ui", metadata={"project_dir": str(paths[0])},
    )
    host.current_book_run_id = run["run_id"]
    stopped = host.request_stop_book_run(run_id=run["run_id"])
    assert stopped["status"] == "stopped_by_user"
    executed = []
    host._resume_runner = lambda run_id: executed.append(run_id)
    resumed = host.resume_book_run(run_id=run["run_id"])
    assert resumed["status"] == "resume_started"
    assert executed == ["run-ui"]
    assert store.get(run["run_id"])["resume_count"] == 1




def test_s2_command_persists_decision_through_unified_service(tmp_path):
    host, paths = _host(tmp_path)
    store = BookRunStore(paths[0])
    run = store.create(
        task_id="task-p1", start_chapter=1, end_chapter=3,
        total_chapters=3, run_id="run-s2-command", metadata={"project_dir": str(paths[0])},
    )
    run["chapters"]["2"] = {
        "state": "secondary_outline", "source_status": "secondary_outline",
        "accepted": False, "prose_status": "missing", "dependency_decision": "pending",
        "failure_history": [{"error_type": "dependency_blocked"}],
    }
    store.update(run["run_id"], expected_version=run["version"], mutator=lambda current: current.update(run))
    pending = host.execute_writing_command(
        "task.decide_s2", run_id=run["run_id"], chapter=2, decision="independent",
    )
    assert pending["status"] == "confirmation_required"
    confirmed = host.execute_writing_command(
        "task.decide_s2", run_id=run["run_id"], chapter=2,
        decision="independent", confirmed=True,
    )
    assert confirmed["ok"] is True
    assert confirmed["status"] == "decision_recorded"
    record = store.get(run["run_id"])["chapters"]["2"]
    assert record["dependency_decision"] == "independent"
    assert record["decision_source"] == "user"
    assert record["accepted"] is False


def test_results_show_without_run_returns_empty_report_paths(tmp_path):
    host, _paths = _host(tmp_path)
    host.get_active_book_run = lambda run_id="": None

    result = host.get_writing_results({})

    assert result["run"] is None
    assert result["rows"] == []
    assert result["chapters"] == {}
    assert result["report_paths"] == {"json": "", "markdown": ""}
    assert result["last_diagnosis"] is None


def test_gui_snapshot_does_not_mark_active_or_failed_run_completed(tmp_path):
    from core.gui_writing_center_mount import project_snapshot

    host, _paths = _host(tmp_path)
    host.get_current_writing_context = lambda: {
        "project": {"name": "书", "chapters_written": 40, "chapters_total": 40, "task_status": "in_progress"},
        "run_id": "run-1",
    }
    host.get_active_book_run = lambda run_id="": {"run_id": "run-1", "status": "running"}
    assert project_snapshot(host)["state"] == "writing"
    host.get_active_book_run = lambda run_id="": {"run_id": "run-1", "status": "failed"}
    assert project_snapshot(host)["state"] == "blocked"
    host.get_active_book_run = lambda run_id="": None
    assert project_snapshot(host)["state"] == "completed"


def test_explicit_chapter_range_rejects_invalid_and_out_of_plan_values():
    from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin as Actions

    assert Actions._explicit_chapter_range({"start": 2, "end": 20}) == (2, 20, "")
    assert Actions._explicit_chapter_range({"chapter": 7}) == (7, 7, "")
    assert Actions._explicit_chapter_range({"start": 9, "end": 3})[0] is None
    assert Actions._explicit_chapter_range({"chapter": "abc"})[0] is None
    plan = {"total_chapters": 40}
    start, end, error = Actions._resolve_batch_range(
        "全本", {"start": 2, "end": 41}, plan, 40, 1,
    )
    assert error is not None
    assert error["status"] == "range_exceeds_plan"
    assert start == end == 0


def test_writing_export_uses_distinct_batch_dirs_and_forwards_options(monkeypatch, tmp_path):
    host, paths = _host(tmp_path)
    calls = []

    class Result:
        success = True
        complete = True

        def as_dict(self):
            return {"success": True, "complete": True}

    def fake_export(project_dir, output_dir, **kwargs):
        calls.append((project_dir, Path(output_dir), kwargs))
        assert Path(output_dir).is_dir()
        return Result()

    import core.book_export_service as export_module
    monkeypatch.setattr(export_module, "export_project", fake_export)
    first = host._export_writing_book({"format": "txt", "include_unverified": True})
    second = host._export_writing_book({"format": "txt", "include_unverified": True})
    assert first["status"] == "complete"
    assert second["status"] == "complete"
    assert calls[0][1] != calls[1][1]
    assert all(path.parent == paths[0] / "06_导出" / "全书合订" for _, path, _ in calls)
    assert all(kwargs["formats"] == ("txt",) for _, _, kwargs in calls)
    assert all(kwargs["include_unverified"] is True for _, _, kwargs in calls)


def test_export_txt_alias_does_not_fall_into_chapter_evaluation(monkeypatch, tmp_path):
    import core.ai_controller_chapter_actions_mixin as chapter_module

    class Host:
        def _handle_full_book_export(self, prompt=""):
            return {"action": "book_export", "prompt": prompt}

    monkeypatch.setattr(
        chapter_module, "_chapter_eval_resolve_targets",
        lambda *_args, **_kwargs: (True, {"action": "chapter_evaluation"}, []),
    )
    from typing import cast

    from core.ai_controller_chapter_actions_mixin import AIChapterActionHandlerMixin as Actions

    controller = cast(Actions, Host())
    result = Actions._handle_chapter_evaluation(
        controller, "把这本小说导出成 TXT", params={"target_chapters": [1]},
    )
    assert result["action"] == "book_export"


def test_real_controller_class_exposes_writing_api():
    from core.ai_controller import AIController

    assert hasattr(AIController, "switch_writing_project")
    assert hasattr(AIController, "execute_writing_command")
    assert hasattr(AIController, "request_stop_book_run")
