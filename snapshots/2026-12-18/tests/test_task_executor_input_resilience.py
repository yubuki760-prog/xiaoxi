"""P347：任务分发、创建/续写、批量进度与动作结果的坏类型安全回归。"""

from core.task_executor import TaskExecutor


class _Planner:
    def __init__(self, plan=None):
        self.plan = plan or {"task_id": "t1", "total_chapters": 2, "project_dir": ""}
        self.saved = []

    def parse_user_request(self, prompt):
        return dict(self.plan)

    def update_plan_status(self, *args, **kwargs):
        return None

    def get_plan(self, task_id):
        return self.plan

    def list_pending_tasks(self):
        return []

    def _save_plan(self, plan):
        self.saved.append(plan)


class _Progress:
    def __init__(self, progress=None):
        self.progress = progress or {}

    def list_pending_tasks(self):
        return []

    def get_next_chapter(self, task_id):
        return 1

    def get_progress(self, task_id):
        return self.progress

    def create_progress_record(self, plan):
        return None


def _executor():
    ex = TaskExecutor()
    ex.task_planner = _Planner()
    ex.progress_tracker = _Progress()
    ex.outline_manager = object()
    return ex


def test_execute_intent_non_mapping_and_non_string_prompt_fall_through():
    ex = _executor()
    ex._detect_actions = lambda prompt: ["chat"]
    assert ex.execute_intent(None, None) is None
    assert ex.execute_intent([], 123) is None


def test_creation_bad_outline_error_and_missing_task_id_do_not_crash(monkeypatch):
    ex = _executor()
    ex.task_planner = _Planner(plan={"total_chapters": 1})
    monkeypatch.setattr(
        "core.outline_application_service.OutlineApplicationService.execute_generation",
        lambda self, plan, prompt: None,
    )
    result = ex._handle_creation_task("写小说")
    assert result["action"] == "chat"
    assert "无效结果" in result["explanation"]

    monkeypatch.setattr(
        "core.outline_application_service.OutlineApplicationService.execute_generation",
        lambda self, plan, prompt: {"success": True, "outline": None},
    )
    result = ex._handle_creation_task("写小说")
    assert result["action"] == "outline_review"
    assert result["task_id"] is None


def test_resume_bad_pending_row_and_total_do_not_crash_or_bypass_batch(monkeypatch):
    ex = _executor()
    ex.progress_tracker.list_pending_tasks = lambda: [None]
    ex.task_planner.get_plan = lambda task_id: None
    assert ex._handle_resume_task("继续")["explanation"] == "❌ 任务计划不存在"

    ex.progress_tracker.list_pending_tasks = lambda: [{"task_id": "t1"}]
    ex.task_planner = _Planner(plan={"task_id": "t1", "total_chapters": "bad"})
    monkeypatch.setattr(ex, "_generate_chapters_batch", lambda plan, start, end: {"start": start, "end": end})
    result = ex._handle_resume_task("继续生成3章")
    assert result == {"start": 1, "end": 1}


def test_batch_outcome_invalid_total_never_reports_completed():
    ex = _executor()
    ex.progress_tracker = _Progress({"completed_chapters": 0})
    result = ex._executor_batch_outcome(
        {"task_id": "t1", "total_chapters": "bad"}, 1, 1,
        [{"chapter": 1, "quality_passed": False}],
    )
    assert result["status"] == "needs_review"
    assert result["failed_chapters"] == [1]

    ex.progress_tracker = object()
    completed = ex._executor_batch_outcome(
        {"task_id": "t1", "total_chapters": None}, 1, 1,
        [{"chapter": 1, "quality_passed": True}],
    )
    assert completed["status"] == "needs_review"
    assert "总章数缺失或无效" in completed["explanation"]


def test_none_generation_result_is_recorded_as_failure_not_crashing():
    ex = _executor()
    errors = []
    ex.error_handler = type("Errors", (), {"record_error": lambda self, **kw: errors.append(kw)})()
    ex.progress_tracker.update_progress = lambda **kw: errors.append(kw)
    ex._record_executor_generation_failure("t1", 1, None)
    assert len(errors) == 2
    assert errors[0]["error_type"] == "generation_failed"


def test_outstanding_bad_progress_and_numbers_fail_closed():
    ex = _executor()
    ex.progress_tracker = _Progress(["bad-row"])
    assert ex._executor_outstanding_chapters("t1", 2) == [1, 2]

    ex.progress_tracker = _Progress({"failed_chapters": [None, "x", 2]})
    ex.progress_tracker.get_completed_chapter_numbers = lambda task_id, project_dir="": None
    assert ex._executor_numbers_outstanding("t1", 2, set()) == [1, 2]


def test_action_and_multi_response_skip_non_mapping_results():
    ex = _executor()
    ex.action_executor = type("Actions", (), {"execute_action": lambda self, action, ctx: None})()
    result = ex._handle_action_execution("执行", ["get_time"])
    assert result["action"] == "chat"
    assert "操作失败" in result["explanation"]
    assert ex._generate_multi_response([("get_time", None), ("get_weather", {"message": "晴"})]).count("天气") == 1


def test_continuation_non_mapping_analysis_returns_failure():
    ex = _executor()
    ex.continuation_analyzer = type(
        "Analyzer", (),
        {
            "extract_file_path": lambda self, prompt: "book.txt",
            "analyze_novel_file": lambda self, path: None,
        },
    )()
    result = ex._handle_continuation_task("续写")
    assert "原作分析失败" in result["explanation"]
