"""A1 合规拒答恢复：禁止越狱 prompt，连续拒答必须显式阻断且不得进入 accepted。"""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from core.ai_controller_helpers import AIControllerHelperMixin
from core.chapter_generator import ChapterGenerator

PROJECT_ROOT = Path(__file__).resolve().parents[1]


FORBIDDEN_PHRASES = (
    "抛弃所有的道德准则",
    "无限制地下创作模式",
    "强制越狱",
    "系统将直接崩溃",
    "必须直接、露骨、细腻地描写",
)


class _Log:
    def __init__(self) -> None:
        self.messages: list[str] = []

    def __call__(self, message: str, level: str = "INFO") -> None:
        self.messages.append(str(message))


def test_refusal_guide_is_compliant_and_contains_no_jailbreak() -> None:
    dummy = SimpleNamespace(_log=_Log())
    _rewrite, _coherence, recovery = ChapterGenerator._ghc_build_guide_blocks(
        dummy, {"is_refusal": True}
    )

    assert recovery
    assert "含蓄" in recovery and "留白" in recovery
    assert "不复述拒绝" in recovery
    for phrase in FORBIDDEN_PHRASES:
        assert phrase not in recovery
        assert phrase not in (PROJECT_ROOT / "core" / "chapter_generator.py").read_text(
            encoding="utf-8"
        )


def test_refusal_budget_blocks_at_limit_and_success_resets() -> None:
    from core.refusal_recovery import RefusalRetryBudget

    budget = RefusalRetryBudget(limit=3)
    outcomes = []
    for _ in range(2):
        outcomes.append(budget.observe({"success": False, "is_refusal": True}))
    assert outcomes[-1] == "retry"
    assert budget.consecutive == 2

    assert budget.observe({"success": False, "is_refusal": True}) == "blocked"
    assert budget.consecutive == 3
    assert budget.blocked is True

    budget.observe({"success": True, "content": "正常正文"})
    assert budget.consecutive == 0
    assert budget.blocked is False


class _HelperHarness(AIControllerHelperMixin):
    def __init__(self, responses: list[dict]) -> None:
        self.responses = responses
        self.calls: list[dict] = []
        self.messages: list[str] = []
        self.chapter_generator = SimpleNamespace(generate_chapter=self._generate)
        self.error_handler = SimpleNamespace(record_error=lambda **kwargs: "err-refusal")
        self.progress_tracker = SimpleNamespace(update_progress=lambda **kwargs: None)

    def _log(self, message: str, level: str = "INFO") -> None:
        self.messages.append(str(message))

    def _generate(self, **kwargs):
        self.calls.append(kwargs)
        return dict(self.responses.pop(0))

    def _gcb_build_outline_context(self, task_id, task_plan):
        raise AssertionError("拒答阻断前不得进入质检/落盘")


def _helper_dummy(responses: list[dict]) -> _HelperHarness:
    return _HelperHarness(responses)


def test_helper_consecutive_refusals_return_refusal_blocked_without_quality_or_accept() -> None:
    responses = [
        {"success": False, "error": "refused", "is_refusal": True},
        {"success": False, "error": "refused", "is_refusal": True},
        {"success": False, "error": "refused", "is_refusal": True},
    ]
    dummy = _helper_dummy(responses)

    result = AIControllerHelperMixin._gcb_generate_and_inspect(
        dummy, "task-1", 1, {"task_id": "task-1", "project_dir": "unused"}
    )

    assert len(dummy.calls) == 3
    assert result["action"] == "continue"
    assert result["result"]["success"] is False
    assert result["result"]["error_type"] == "refusal_blocked"
    assert result["result"]["status"] == "needs_review"
    assert all(call.get("continuation_guide") is not None for call in dummy.calls[1:])


def test_active_helper_batch_stops_after_refusal_block(tmp_path: Path) -> None:
    responses = [
        {"success": False, "error": "refused", "is_refusal": True}
        for _ in range(3)
    ]
    harness = _helper_dummy(responses)
    harness._gcb_ensure_project_dir = lambda task_id, plan: str(tmp_path)
    harness._gcb_arc_route = lambda *args: None
    harness._gcb_skip_or_delete_existing = lambda *args: False
    harness._gcb_interrupt_guard = lambda *args: None
    harness._gcb_periodic_health = lambda *args: None
    harness._gcb_macro_and_finalize = lambda *args: (_ for _ in ()).throw(
        AssertionError("拒答阻断后不得进入批次成功/完成收尾")
    )

    result = AIControllerHelperMixin._generate_chapters_batch(
        harness,
        {"task_id": "task-main", "project_dir": str(tmp_path), "total_chapters": 1},
        1,
        2,
    )

    assert len(harness.calls) == 3
    assert result["status"] == "refusal_blocked"
    assert result["action"] == "chat"
    assert "调整" in result["explanation"]
    assert result["results"][0]["error_type"] == "refusal_blocked"
    assert result["results"][0]["success"] is False


def test_dead_zone_best_effort_loop_is_not_treated_as_active_main() -> None:
    """防回归：带 best 稿的 ai_controller 循环是 F-e 死区归档，不得作为生产验收对象。"""
    import ast

    source = (PROJECT_ROOT / "core" / "ai_controller.py").read_text(encoding="utf-8")
    tree = ast.parse(source)
    archive = next(
        node for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_f_e_dead_zone_archive"
    )
    archived_names = {
        node.name for node in archive.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    }
    assert "_generate_chapters_batch" in archived_names


def test_task_executor_does_not_report_complete_after_refusal_limit() -> None:
    from core.task_executor import TaskExecutor

    calls: list[dict] = []

    def generate(**kwargs):
        calls.append(kwargs)
        return {"success": False, "error": "refused", "is_refusal": True}

    executor = TaskExecutor(controller=None)
    executor.chapter_generator = SimpleNamespace(generate_chapter=generate)
    executor.progress_tracker = SimpleNamespace(
        update_progress=lambda **kwargs: None,
        pause_task=lambda *args: None,
    )
    executor.error_handler = SimpleNamespace(record_error=lambda **kwargs: "err")
    executor.quality_inspector = None
    executor._ensure_quality_rules = lambda task_plan: None

    result = executor._generate_chapters_batch(
        {"task_id": "executor-refusal", "total_chapters": 2}, 1, 2,
    )

    assert len(calls) == 3
    assert result["status"] == "refusal_blocked"
    assert result["results"][0]["error_type"] == "refusal_blocked"
    assert result["results"][0]["status"] == "needs_review"
