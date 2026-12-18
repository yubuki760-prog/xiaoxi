"""写作中心项目闭环：解绑、创建后切换、主窗口同步与托盘续跑挂载。"""
from __future__ import annotations

import json
from pathlib import Path

from core.ai_controller_writing_entry_mixin import AIWritingEntryMixin


class _PSM:
    def __init__(self, pid):
        self.pid = pid
        self.infos = []

    def detach_project_context(self):
        self.infos.append({"detached": True})
        self.pid = ""


class _Planner:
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


class _Reuse:
    def __init__(self):
        self.current = None

    def set_current_project(self, pid, directory, name):
        self.current = (pid, directory, name)

    def clear_current_project(self):
        self.current = None


class _Context:
    def __init__(self):
        self.project_dir = ""

    def set_project_dir(self, path):
        self.project_dir = path


class _Host(AIWritingEntryMixin):
    def __init__(self, root, projects):
        self.project_root = root
        self._writing_project_service_instance = None
        self.project_state = _PSM("p1")
        self.current_project_id = "p1"
        self.current_task_id = "task-1"
        self.current_task_status = "in_progress"
        self.task_planner = _Planner(projects[0])
        self.project_reuse_manager = _Reuse()
        self.context_builder = _Context()
        self.outline_manager = None
        self.chapter_generator = None
        self.current_book_run_id = ""
        self._pending_writing_plan = {"old": True}
        self._pending_final_spec = {"old": True}
        self.current_intent_params = {"old": True}

    def _current_book_project_dir(self):
        return str(self.task_planner.project_dir)


def _project(root, pid, title):
    path = root / f"作品_{pid}"
    (path / "system" / "task_plans").mkdir(parents=True)
    (path / "system" / "project_state.json").write_text(
        json.dumps({"project_id": pid, "project_dir": str(path), "title": title}), encoding="utf-8",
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
    return _Host(root, paths), paths


def test_clear_project_unbinds_planner_and_preserves_manuscripts(tmp_path):
    host, paths = _host(tmp_path)
    result = host.clear_writing_project()
    assert result["ok"] is True and result["status"] == "project_cleared"
    assert host.current_project_id == ""
    assert host.current_task_id == ""
    assert host._current_book_project_dir() == ""
    assert host.task_planner.project_dir == ""
    assert host.task_planner.plans_dir == ""
    assert host.context_builder.project_dir == ""
    assert host.project_state.pid == ""
    assert host.project_reuse_manager.current is None
    assert host._pending_writing_plan is None
    assert paths[0].is_dir()
    workspace = host._writing_project_service().load_workspace()
    assert workspace["last_project_dir"] == ""
    assert workspace["last_formal_project_id"] == ""


def test_psm_detach_keeps_progress_and_skips_disk_commit():
    import threading

    from core.project_state_manager import ProjectState, ProjectStateManager

    manager = object.__new__(ProjectStateManager)
    manager._lock = threading.RLock()
    manager._state = ProjectState(
        project_id="p1", project_dir="/books/p1", task_id="task-1", completed_chapters=12,
    )
    manager._subscribers = {}
    manager._log_callback = None
    writes = []
    manager._persist_locked = lambda: writes.append("persist") or True
    manager._sync_to_state_bus_locked = lambda: writes.append("bus")
    manager.detach_project_context()
    assert manager.get_project_id() is None
    assert manager.get_project_dir() is None
    assert manager.get_task_id() is None
    assert manager._state.completed_chapters == 12
    assert writes == ["bus"]


def test_writing_wizard_direct_create_registers_and_switches_once(tmp_path, monkeypatch):
    import core.writing_project_creation as creation_module

    host, paths = _host(tmp_path)
    calls = []

    def fake_create(_service, spec, *, create_outline):
        calls.append((dict(spec), create_outline))
        return {
            "action": "project_created", "status": "complete",
            "project_dir": str(paths[1]), "task_id": "task-p2",
        }

    monkeypatch.setattr(creation_module, "create_from_wizard", fake_create)
    host._apply_project_context = lambda project: calls.append(("switch", project.project_id))
    result = host.execute_writing_command(
        "project.new", confirmed=True, create_outline=False,
        spec={"title": "新书", "total_word_count": 240000, "genre": "科幻"},
    )
    assert result["ok"] is True, result
    assert result["data"]["project_dir"] == str(paths[1])
    assert calls[0][1] is False
    assert calls[0][0]["total_word_count"] == 240000
    assert "total_chapters" not in calls[0][0]
    assert calls[1] == ("switch", "p2")
    workspace = host._writing_project_service().load_workspace()
    assert str(paths[1]) in workspace["registered_projects"]


def test_wizard_created_but_switch_failure_keeps_project_dir_visible(tmp_path, monkeypatch):
    import core.writing_project_creation as creation_module

    host, paths = _host(tmp_path)
    monkeypatch.setattr(creation_module, "create_from_wizard", lambda *_args, **_kwargs: {
        "action": "project_created", "project_dir": str(paths[1]), "task_id": "task-p2",
    })
    host._apply_project_context = lambda _project: (_ for _ in ()).throw(RuntimeError("switch boom"))
    result = host._create_writing_project({"spec": {"title": "新书"}, "create_outline": False})
    assert result["status"] == "created_but_not_switched"
    assert result["project_dir"] == str(paths[1])
    assert "已创建" in result["message"]
    assert result["next_actions"][0]["command_id"] == "project.add_directory"


def test_mount_project_change_updates_main_window_without_topic_mutation():
    from core.gui_writing_center_mount import sync_main_window_project

    class Root:
        title_text = ""

        def title(self, text):
            self.title_text = text

    app = type("App", (), {"root": Root(), "project_id": "p1", "active_topic": "旧话题"})()
    sync_main_window_project(app, {"project": {"project_id": "p2", "name": "第二本"}})
    assert app.project_id == "p2"
    assert app.root.title_text == "筱溪 - 当前书稿：第二本"
    assert app.active_topic == "旧话题"


def test_mount_existing_window_resumes_only_when_requested():
    from core.gui_writing_center_mount import mount_writing_center

    class Window:
        def winfo_exists(self):
            return True

        def deiconify(self):
            return None

        def lift(self):
            return None

    class Widget:
        def __init__(self):
            self.resumes = 0

        def resume_from_tray(self):
            self.resumes += 1

    widget = Widget()
    app = type("App", (), {
        "_writing_center_window": Window(), "_writing_center_widget": widget,
    })()
    assert mount_writing_center(app) is widget
    assert widget.resumes == 0
    assert mount_writing_center(app, resume=True) is widget
    assert widget.resumes == 1
