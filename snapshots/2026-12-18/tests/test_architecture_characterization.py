"""迁移前特征基线：PSM 状态机、路由注册/分派、任务恢复与章节区间。

不构造完整 AIController、不调用 LLM、不写真实项目目录。
这些测试锁定当前可观察行为，后续应用服务迁移必须保持或显式登记差异。
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from core import project_state_manager as psm_module
from core.ai_controller import AIController, _ask_ai_resolve_handler
from core.intent_schema import build_action_registry
from core.project_state_manager import ProjectState, ProjectStateManager, ProjectStatus


@pytest.fixture
def psm(tmp_path, monkeypatch):
    monkeypatch.setattr(psm_module, "STATE_STORAGE_DIR", tmp_path / "legacy_states")
    manager = ProjectStateManager()
    manager.initialize()
    monkeypatch.setattr(manager, "_sync_to_state_bus_locked", lambda: None)
    yield manager
    ProjectStateManager.reset_instance_for_test()


def _bind_project(manager: ProjectStateManager, tmp_path: Path) -> None:
    manager.set_project_info(
        project_id="proj-char-001", task_id="task-char-001",
        project_dir=str(tmp_path), title="特征项目", genre="测试",
        source="characterization",
    )


def _advance_to_writing(psm: ProjectStateManager) -> None:
    transitions = (
        (ProjectStatus.PLANNING, "start"),
        (ProjectStatus.SPEC_CONFIRMED, "spec"),
        (ProjectStatus.OUTLINE_GENERATING, "outline"),
        (ProjectStatus.OUTLINE_GENERATED, "done"),
    )
    for status, reason in transitions:
        assert psm.transition_to(status, reason=reason, source="test")
    assert psm.set_outline_confirmed(True, source="test")
    assert psm.transition_to(ProjectStatus.IN_PROGRESS, reason="chapter", source="test")


def _assert_writing_state_and_disk(psm: ProjectStateManager, tmp_path: Path,
                                   events: list, planner_syncs: list) -> None:
    snapshot = psm.get_state()
    assert snapshot.status == ProjectStatus.IN_PROGRESS
    assert snapshot.outline_confirmed is True
    assert snapshot.creation_allowed is True
    assert len(events) == 6
    assert planner_syncs[-1] == ("task-char-001", "in_progress")
    state_file = tmp_path / "system" / "project_state.json"
    assert state_file.exists()
    disk = json.loads(state_file.read_text(encoding="utf-8"))
    assert disk["status"] == "in_progress"
    assert disk["project_id"] == "proj-char-001"
    assert len(disk["status_history"]) >= 5


def test_psm_transition_persists_and_notifies_once(psm, tmp_path):
    _bind_project(psm, tmp_path)
    events = []

    def record_event(old, new):
        del old
        events.append(new.status)

    psm.subscribe("char", record_event)
    planner_syncs = []
    psm.set_task_planner_sync(
        lambda task_id, status: planner_syncs.append((task_id, status))
    )
    _advance_to_writing(psm)
    assert psm.get_status() == ProjectStatus.IN_PROGRESS
    _assert_writing_state_and_disk(psm, tmp_path, events, planner_syncs)


def test_psm_rejects_illegal_transition_and_force_is_explicit(psm, tmp_path):
    _bind_project(psm, tmp_path)
    assert not psm.transition_to(ProjectStatus.COMPLETED, reason="illegal", source="test")
    assert psm.get_status() == ProjectStatus.NONE

    assert psm.transition_to(
        ProjectStatus.IN_PROGRESS, reason="recovery", source="test_force", force=True
    )
    history = psm.get_state().status_history
    assert history[-1]["source"] == "test_force"
    assert history[-1]["reason"] == "recovery"


def test_psm_duplicate_writes_do_not_notify_or_rewrite(psm, tmp_path):
    _bind_project(psm, tmp_path)
    psm.set_outline_exists(True, source="test")
    events = []
    psm.subscribe("char", lambda old, new: events.append(new))
    before = psm.get_state().updated_at

    psm.set_outline_exists(True, source="repeat")
    psm.set_creation_allowed(psm.get_state().creation_allowed, source="repeat")
    psm.transition_to(ProjectStatus.NONE, reason="same", source="repeat")

    assert events == []
    assert psm.get_state().updated_at == before


def test_psm_old_status_alias_and_ready_policy(psm, tmp_path):
    assert ProjectStatus.from_string("writing") == ProjectStatus.IN_PROGRESS
    assert ProjectStatus.from_string("done") == ProjectStatus.COMPLETED
    assert ProjectStatus.PLANNING.to_legacy() == "planned"
    assert not psm.is_ready_for_writing()

    _bind_project(psm, tmp_path)
    psm.transition_to(ProjectStatus.OUTLINE_CONFIRMED, force=True, reason="fixture")
    assert psm.is_ready_for_writing()
    psm.set_creation_allowed(False, source="manual_block")
    assert not psm.is_ready_for_writing()


class _RoutingHost:
    def __init__(self, registry):
        self._action_registry = registry
        self.logs = []
        self.chat_calls = 0

    def _log(self, msg, level="INFO"):
        del level
        self.logs.append(msg)

    def _handle_chat(self, *args, **kwargs):
        del args, kwargs
        self.chat_calls += 1
        return {"action": "chat", "ok": True}

    def _handle_outline_confirmation(self, *args, **kwargs):
        del args, kwargs
        return {"action": "outline_confirmation", "ok": True}

    def _handle_not_implemented(self, *args, **kwargs):
        del args, kwargs
        return {"action": "capability_gap_recorded", "success": False}


def test_action_registry_covers_schema_and_every_handler_is_named():
    registry = build_action_registry()
    assert len(registry) >= 14
    for action, (method_name, requires_params) in registry.items():
        assert action
        assert method_name
        assert isinstance(requires_params, bool)


def test_resolve_handler_registered_and_unregistered_capability_discovery():
    def custom(prompt):
        return prompt

    host = _RoutingHost({"custom": (custom, False)})
    handler, requires = _ask_ai_resolve_handler(host, "custom")
    assert handler is custom
    assert requires is False

    fallback, requires_params = _ask_ai_resolve_handler(host, "unknown_action")
    assert fallback.__name__ == "_handle_not_implemented"
    assert requires_params is True
    assert fallback(host, "做一件未注册的事")["action"] == "capability_gap_recorded"
    assert host.chat_calls == 0

    chat_handler, _ = _ask_ai_resolve_handler(host, "chat")
    assert chat_handler.__name__ == "_handle_chat"


class _PlanHost:
    def __init__(self, plan=None, tasks=None, current_task_id="t1", project_id="p1"):
        self.current_task_id = current_task_id
        self.current_project_id = project_id
        self.current_intent_params = {}
        self.task_planner: _PlanHost._Planner | None = self._Planner(plan, tasks or [])
        self.logs = []

    class _Planner:
        def __init__(self, plan, tasks):
            self.plan = plan
            self.tasks = tasks

        def get_plan(self, task_id):
            del task_id
            return self.plan

        def list_pending_tasks(self):
            return [item for item in self.tasks if item.get("status") == "pending"]

        def list_all_tasks(self):
            return self.tasks

    def _log(self, msg, level="INFO"):
        del level
        self.logs.append(msg)

    _task_plan_from_current_task = AIController._task_plan_from_current_task
    _find_task_plan_by_project = AIController._find_task_plan_by_project
    _resolve_task_plan_for_writing = AIController._resolve_task_plan_for_writing


def test_resolve_task_plan_prefers_current_then_pending_then_project():
    current = {"task_id": "current"}
    host = _PlanHost(plan=current)
    assert host._resolve_task_plan_for_writing() is current

    pending = {"task_id": "pending", "status": "pending"}
    host = _PlanHost(plan=None, tasks=[pending])
    assert host._resolve_task_plan_for_writing() is pending

    by_project = {"task_id": "project", "project_id": "p1"}
    host = _PlanHost(plan=None, tasks=[by_project], current_task_id="")
    assert host._resolve_task_plan_for_writing() is by_project


class _RangeHost:
    def __init__(self, completed=0, params=None):
        self.completed = completed
        self.current_intent_params = params or {}
        self.logs = []

    def _log(self, msg, level="INFO"):
        del level
        self.logs.append(msg)

    def _get_last_completed_chapter(self, task_plan):
        del task_plan
        return self.completed

    _compute_chapter_range = AIController._compute_chapter_range


def test_chapter_range_explicit_batch_and_resume(tmp_path):
    plan = {"task_id": "t1", "project_dir": str(tmp_path)}

    host = _RangeHost(params={"target_chapters": [3, 5]})
    assert host._compute_chapter_range(plan, 20) == (3, 5)

    host = _RangeHost(completed=4, params={"batch_size": 3})
    assert host._compute_chapter_range(plan, 10) == (5, 7)

    host = _RangeHost(completed=4)
    assert host._compute_chapter_range(plan, 10) == (5, 5)


def test_chapter_range_skips_only_real_body_not_outline(tmp_path):
    chapter_dir = tmp_path / "02_章节" / "第005章"
    chapter_dir.mkdir(parents=True)
    # 仅章纲/占位文本，小于正文阈值且文件名不是正文，不应跳过。
    (chapter_dir / "chapter_05.txt").write_text("章纲占位", encoding="utf-8")

    host = _RangeHost(completed=4)
    plan = {"task_id": "t1", "project_dir": str(tmp_path)}
    assert host._compute_chapter_range(plan, 10) == (5, 5)

    (chapter_dir / "正文.md").write_text("这是足够长的正式正文内容" * 3, encoding="utf-8")
    assert host._compute_chapter_range(plan, 10) == (6, 6)


def test_project_state_snapshot_is_deep_copy():
    state = ProjectState(project_id="p1")
    snapshot = state.to_dict()
    snapshot["project_id"] = "changed"
    assert state.project_id == "p1"


class _CreationHost:
    def __init__(self):
        self.logs = []
        self.saved_plans = []
        self.task_planner = self

    def _save_plan(self, plan):
        self.saved_plans.append(dict(plan))

    def _log(self, msg, level="INFO"):
        del level
        self.logs.append(msg)

    _apc_detect_creation_intent = AIController._apc_detect_creation_intent
    _apc_merge_spec_into_task_plan = AIController._apc_merge_spec_into_task_plan


def test_creation_intent_guards_and_spec_merge_protects_task_fields():
    host = _CreationHost()
    strong = host._apc_detect_creation_intent("创建一个小说工程")
    assert strong["has_strong_action"] is True
    brainstorm = host._apc_detect_creation_intent("先别创建，我只是想聊聊构思")
    assert brainstorm["has_brainstorm"] is True
    assert brainstorm["has_cancel"] is False

    plan = {"task_id": "task-old", "status": "planned", "title": "旧名", "word_count": 100000}
    spec = {
        "task_id": "must-not-overwrite", "status": "completed",
        "title": "新名", "word_count": 200000,
        "_derived_fields": ["word_count"],
    }
    host._apc_merge_spec_into_task_plan(spec, plan, "task-old")
    assert plan["task_id"] == "task-old"
    assert plan["status"] == "planned"
    assert plan["title"] == "新名"
    assert plan["word_count"] == 100000
    assert host.saved_plans == [plan]


class _OutlineHost:
    def __init__(self, manager=None, project_dir=""):
        self.outline_manager = manager
        self.current_project_id = project_dir

    _check_outline_physical_exists = AIController._check_outline_physical_exists


class _OutlineManager:
    def __init__(self, outline=None, path=None):
        self.outline = outline
        self.path = path

    def get_outline(self, task_id):
        del task_id
        return self.outline

    def get_outline_path(self, task_id):
        del task_id
        return self.path


def test_outline_exists_prefers_manager_then_disk_and_handles_missing(tmp_path):
    host = _OutlineHost(_OutlineManager(outline={"chapters": []}))
    assert host._check_outline_physical_exists("t1") is True
    assert host._check_outline_physical_exists("") is False

    outline_dir = tmp_path / "01_大纲"
    outline_dir.mkdir()
    (outline_dir / "master_outline.json").write_text("{}", encoding="utf-8")
    host = _OutlineHost(_OutlineManager(), str(tmp_path))
    assert host._check_outline_physical_exists("t1") is True

    host = _OutlineHost(_OutlineManager(), str(tmp_path / "missing"))
    assert host._check_outline_physical_exists("t1") is False


class _BatchHost:
    _gcb_batch_counts = AIController._gcb_batch_counts
    _gcb_total_chapters = AIController._gcb_total_chapters


def test_chapter_batch_counts_and_invalid_total_are_deterministic():
    host = _BatchHost()
    results = [
        {"success": True, "quality_passed": True},
        {"success": True, "quality_passed": False},
        {"success": False},
    ]
    assert host._gcb_batch_counts(results) == (2, 1, 3)
    assert host._gcb_total_chapters({"total_chapters": "bad"}) == 1
    assert host._gcb_total_chapters({}) == 1


def test_psm_subscriber_failure_does_not_block_other_callbacks(psm, tmp_path):
    _bind_project(psm, tmp_path)
    calls = []

    def broken(old, new):
        del old, new
        message = "subscriber failure"
        raise RuntimeError(message)

    def healthy(old, new):
        del old
        calls.append(new.status)

    psm.subscribe("broken", broken)
    psm.subscribe("healthy", healthy)
    assert psm.transition_to(ProjectStatus.PLANNING, reason="test", source="test")
    assert calls == [ProjectStatus.PLANNING]
    assert psm.get_status() == ProjectStatus.PLANNING


def test_creation_cancel_and_modify_flags_are_distinct():
    host = _CreationHost()
    cancelled = host._apc_detect_creation_intent("取消创建，算了")
    assert cancelled["has_cancel"] is True
    modified = host._apc_detect_creation_intent("把主角改成女性，再增加一个势力")
    assert modified["has_modify"] is True


def test_outline_manager_exception_falls_back_to_disk(tmp_path):
    class BrokenManager:
        def get_outline(self, task_id):
            del task_id
            message = "outline broken"
            raise RuntimeError(message)

    outline_dir = tmp_path / "01_大纲"
    outline_dir.mkdir()
    (outline_dir / "volume_01.json").write_text("{}", encoding="utf-8")
    host = _OutlineHost(BrokenManager(), str(tmp_path))
    assert host._check_outline_physical_exists("t1") is True


def test_duplicate_chapter_results_are_counted_once_per_input_row():
    """重复事件/重放不得在计数层额外加一；幂等去重由后续提交服务负责。"""
    host = _BatchHost()
    row = {"success": True, "quality_passed": True, "chapter_num": 5}
    assert host._gcb_batch_counts([row, row]) == (2, 2, 2)
    assert host._gcb_batch_counts([row]) == (1, 1, 1)


def test_plan_lookup_without_planner_returns_none():
    host = _PlanHost()
    host.task_planner = None
    assert host._task_plan_from_current_task() is None


def test_psm_cross_test_isolation_a_leaves_singleton():
    """（顺序对 a，GI-20261217-192423）模拟批跑前序测试经 get_instance 留下单例。"""
    inst = ProjectStateManager.get_instance()
    assert inst is ProjectStateManager.get_instance()
    # 故意不清理：复现批跑顺序耦合的污染源


def test_psm_cross_test_isolation_b_direct_construction_survives(tmp_path, monkeypatch):
    """（顺序对 b）前序单例残留下，直建序列必须仍可用；批跑 RuntimeError 即回归。"""
    monkeypatch.setattr(psm_module, "STATE_STORAGE_DIR", tmp_path / "legacy_states")
    manager = ProjectStateManager()
    manager.initialize()
    assert manager is not None
    ProjectStateManager.reset_instance_for_test()
