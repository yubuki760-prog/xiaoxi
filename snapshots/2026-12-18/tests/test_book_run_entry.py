"""BookRun 在活跃批量入口的接线契约。"""

from __future__ import annotations

import random
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.ai_controller_helpers import AIControllerHelperMixin
from core.book_run import BookRunStore


@pytest.fixture(autouse=True)
def _offline_accepted_summary(monkeypatch):
    """BookRun 入口测试只验证批次状态，不调用真实摘要 LLM。"""
    def fake_summary(_content, *, chapter=0, **_kwargs):
        return {
            "summary": f"第{chapter}章中人物核对线索并推进当前调查，在章末留下需要下一章承接的新发现与未完成动作。",
            "status": "actual_chapter_summary",
        }

    monkeypatch.setattr("core.chapter_accepted_summary.generate_accepted_summary", fake_summary)


def _chapter_prose(chapter: int) -> str:
    subjects = ("林夏", "周远", "陈默", "苏晴", "顾川", "沈青")
    events = (
        "在旧档案馆翻出一页被涂改的名单", "从监控录像里认出陌生的访客",
        "沿着排水沟找到生锈的钥匙", "在医院走廊听见断续的呼救",
        "把藏在书页里的密码抄进笔记本", "核对船票后发现时间被人改动",
    )
    actions = (
        "决定连夜查明真相", "握紧门把手推开房门", "取出地图标记新的路线",
        "答应与知情者见面", "发现档案缺少关键一页", "意识到有人提前来过",
    )
    rng = random.Random(1000 + chapter)
    paragraphs = [
        f"{rng.choice(subjects)}{rng.choice(events)}，随后{rng.choice(actions)}。"
        for _ in range(8)
    ]
    return f"第{chapter}章\n\n" + "".join(paragraphs)


class Generator:
    def __init__(self):
        self.calls = []

    def generate_chapter(self, **kwargs):
        chapter = kwargs["chapter_num"]
        self.calls.append(chapter)
        path = Path(kwargs["task_plan"]["project_dir"]) / "02_章节" / f"第{chapter:03d}章" / "正文.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_chapter_prose(chapter), encoding="utf-8")
        return {"success": True, "filepath": str(path)}


class Controller(AIControllerHelperMixin):
    def __init__(self):
        self.chapter_generator = Generator()
        self.quality_inspector = SimpleNamespace(inspect_chapter=lambda **kw: {
            "score": 80, "passed": True, "issues": [], "l0_violations": [],
        })
        self.progress_tracker = SimpleNamespace(update_progress=lambda **kw: None)
        self.error_handler = SimpleNamespace(record_error=lambda **kw: "err")
        self.log_callback = None
        self.current_project_dir_path = None
        self.current_project_dir = None
        self.outline_manager = None
        self.questions = []
        self.completed = False

    def _log(self, message, level="INFO"):
        pass

    def _gcb_ensure_project_dir(self, task_id, plan):
        return plan["project_dir"]

    def _gcb_arc_route(self, *args):
        raise AssertionError("BookRun 模式不得被 arc 路径绕过")

    def _gcb_completion_finalize(self, *args):
        self.completed = True
        return {"action": "chat", "status": "completed", "task_id": args[0]}


def test_batch_entry_runs_full_target_without_continue_prompt(tmp_path):
    controller = Controller()
    plan = {
        "task_id": "task-entry", "project_dir": str(tmp_path), "total_chapters": 3,
        "book_run_full_book": True, "genre": "", "quality_rules": {},
    }
    result = controller._generate_chapters_batch(plan, 1, 1)
    assert result["status"] == "completed"
    assert controller.chapter_generator.calls == [1, 2, 3]
    assert controller.completed is True
    assert "回复'继续生成'" not in result.get("explanation", "")
    run_path = tmp_path / "system" / "book_runs"
    run_files = [path for path in run_path.glob("*.json") if ".quarantine." not in path.name]
    assert len(run_files) == 1
    import json
    run = json.loads(run_files[0].read_text(encoding="utf-8"))
    assert run["target"]["end"] == 3
    assert run["counts"]["formal"] == 3


def test_startup_recovers_expired_run_without_user_input(tmp_path, monkeypatch):
    store = BookRunStore(tmp_path)
    run = store.create(
        run_id="task_task-entry_1-3", task_id="task-entry", start_chapter=1,
        end_chapter=3, total_chapters=3, plan_revision=1,
    )
    store.update(
        run["run_id"], expected_version=run["version"],
        mutator=lambda item: item.update({"owner": "dead-pid", "lease_expires_at": "2000-01-01T00:00:00+00:00"}),
    )
    controller = Controller()
    controller.current_project_dir_path = str(tmp_path)
    controller._formal_project_restored = True
    controller.task_planner = SimpleNamespace(
        list_all_tasks=lambda: [{"task_id": "task-entry", "project_dir": str(tmp_path), "total_chapters": 3}],
        get_task=lambda task_id: {"task_id": task_id, "project_dir": str(tmp_path), "total_chapters": 3},
    )
    recovered = controller._resume_book_runs_on_startup()
    assert len(recovered) == 1
    assert recovered[0]["status"] == "completed"
    assert controller.chapter_generator.calls == [1, 2, 3]


def test_startup_recovery_requires_explicit_formal_restore_permission(tmp_path):
    controller = Controller()
    controller.current_project_dir_path = str(tmp_path)
    controller._formal_project_restored = False
    scanned = []

    class ForbiddenStore:
        def __init__(self, _path):
            scanned.append("scanned")

    import core.book_run as book_run_module
    original = book_run_module.BookRunStore
    book_run_module.BookRunStore = ForbiddenStore
    try:
        assert controller._resume_book_runs_on_startup() == []
    finally:
        book_run_module.BookRunStore = original
    assert scanned == []


def test_batch_route_marks_full_book_and_keeps_continue_start(tmp_path):
    from core.ai_controller import AIController

    captured = {}

    def generate(plan, start_chapter, end_chapter, force_overwrite=False):
        captured.update({"plan": plan, "start": start_chapter, "end": end_chapter})
        return {"status": "completed"}

    planner = SimpleNamespace(_save_plan=lambda plan: None)
    controller = SimpleNamespace(
        _get_active_task_plan=lambda: ("task-route", {
            "task_id": "task-route", "total_chapters": 30, "project_dir": str(tmp_path),
        }),
        _safe_int=lambda value, default: int(value or default),
        _get_last_generated_chapter=lambda plan: 7,
        _set_task_status=lambda status: None,
        _log=lambda *args, **kwargs: None,
        _generate_chapters_batch=generate,
        current_task_status="in_progress",
        task_planner=planner,
    )
    result = AIController._handle_batch_generation(controller, "继续写到全本完成")
    assert result["status"] == "completed"
    assert captured["start"] == 8
    assert captured["end"] == 30
    assert captured["plan"]["book_run_full_book"] is True
    assert captured["plan"]["requested_end"] == 30


def test_explicit_short_batch_does_not_silently_expand(tmp_path):
    controller = Controller()
    controller._gcb_arc_route = lambda *args: None
    controller._gcb_skip_or_delete_existing = lambda *args: False
    controller._gcb_interrupt_guard = lambda *args: None
    controller._gcb_periodic_health = lambda *args: None
    controller._gcb_macro_and_finalize = lambda *args: {"status": "in_progress"}
    plan = {"task_id": "task-short", "project_dir": str(tmp_path), "total_chapters": 3}
    controller._generate_chapters_batch(plan, 1, 1)
    assert controller.chapter_generator.calls == [1]


@pytest.mark.parametrize(
    ("stale_plan", "start", "end", "expected_end"),
    [
        ({"requested_end": 100, "book_run_full_book": True}, 5, 5, 5),
        ({"requested_end": 5, "book_run_full_book": True}, 5, 5, 5),
        ({"requested_end": 80}, 5, 6, 6),
        ({"requested_end": 100, "book_run_full_book": True}, 6, 15, 15),
    ],
)
def test_stale_requested_end_does_not_expand_new_short_request(
    tmp_path, monkeypatch, stale_plan, start, end, expected_end,
):
    controller = Controller()
    plan = {
        "task_id": "task-stale-range", "project_dir": str(tmp_path),
        "total_chapters": 100, **stale_plan,
    }
    calls = []

    def capture_run(task_plan, project_dir, run_start, target_end, total):
        calls.append((run_start, target_end, total))
        return {"action": "chat", "status": "blocked"}

    monkeypatch.setattr(controller, "_gcb_run_book_run", capture_run)
    controller._generate_chapters_batch(plan, start, end)
    assert calls == [(start, expected_end, 100)]
