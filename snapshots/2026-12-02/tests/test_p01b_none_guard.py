"""P0-1b Optional 判空高危子集回归用例。

覆盖三处「真 None 崩溃点」——运行到该路径必抛 TypeError/AttributeError，
修复后应返回显式 chat 兜底 dict / 正常结果 dict，而非崩溃。

用 FakeSelf + unbound 调用真实 AIController / QualityInspector 实现，
只 stub 崩溃路径所需最小属性，禁止网络与重 IO。
"""

from core.ai_controller import AIController
from core.quality_inspector import QualityInspector


class FakeOutlineSelf:
    """只带 _handle_outline_confirmed 崩溃路径所需属性的假 self。

    pending_tasks 非空但无 outline_generated / in_progress 任务，
    走 recovery 分支且 recovery 成功却不返回 task_plan → 触发 None 下标崩溃。
    """

    def __init__(self):
        self.logs = []

    def _log(self, msg, level="INFO"):
        self.logs.append((level, msg))

    def _set_creation_allowed(self, allowed, reason):
        self.creation_allowed = allowed

    class _FakeTaskPlanner:
        def list_pending_tasks(self):
            return [{"task_id": "T1", "status": "planned"}]

    def __getattr__(self, name):
        if name == "task_planner":
            return FakeOutlineSelf._FakeTaskPlanner()
        if name == "_recover_task_from_outline_files":
            # 恢复成功但缺 task_plan 键 → task_plan 仍为 None
            return lambda: {"success": True}
        raise AttributeError(name)


class FakeRewriteSelf:
    """只带 _handle_chapter_rewrite 崩溃路径所需属性的假 self。

    current_intent_params 存在但为 None → params.get 崩溃。
    """

    def __init__(self):
        self.current_intent_params = None


class FakeQualitySelf:
    """只带 inspect_chapter_with_retry 崩溃路径所需属性的假 self。

    每次评分 overall_score <= 0 → best_result 始终为 None → 下标崩溃。
    """

    max_retry_count = 0
    internal_log_enabled = False

    def __init__(self):
        self.logs = []

    def _log(self, msg, level="INFO"):
        self.logs.append((level, msg))

    def inspect_chapter(self, **kwargs):
        return {"overall_score": 0, "passed": False, "issues": []}


def test_outline_confirmed_recovery_without_task_plan_returns_chat():
    """recovery 成功但缺 task_plan 时应返回 chat 兜底，而非 TypeError。"""
    fs = FakeOutlineSelf()
    result = AIController._handle_outline_confirmed(fs, "确认大纲")

    assert isinstance(result, dict)
    assert result.get("action") == "chat"
    assert "未找到待确认的大纲" in result.get("explanation", "")


def test_chapter_rewrite_none_intent_params_returns_chat():
    """current_intent_params 为 None 时应返回「未指定章节」chat，而非 AttributeError。"""
    fs = FakeRewriteSelf()
    result = AIController._handle_chapter_rewrite(fs, "重写第3章", None)

    assert isinstance(result, dict)
    assert result.get("action") == "chat"
    assert "未指定需要重写的章节" in result.get("explanation", "")


def test_inspect_with_retry_zero_score_returns_result_dict():
    """评分始终 <=0 时应返回结果 dict，而非 best_result 下标 TypeError。"""
    fs = FakeQualitySelf()
    result = QualityInspector.inspect_chapter_with_retry(fs, "正文", 1, {}, {}, None)

    assert isinstance(result, dict)
    assert result.get("success") is False
    assert result.get("quality_status") == "needs_manual_review"
