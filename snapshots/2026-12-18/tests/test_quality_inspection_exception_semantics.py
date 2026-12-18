"""D16 回归：质检「数据缺失/异常」检查不得把章节判为不合格。

run3/run4 实拍：helpers 调用 inspect_chapter 未传 outline_data → 8 个大纲依赖检查
全部返回 passed=False/score=50/is_exception=True → 每章被系统性地判不合格（合格恒 0/1），
总分被 50 分维度拖低。语义应为：无法验证 ≠ 不合格。
"""
from typing import Any, cast

from core.quality_inspection_runtime import build_ai_tasks
from core.quality_inspector import QualityInspector


def test_exception_checks_do_not_fail_chapter():
    inspector = object.__new__(QualityInspector)  # 只测纯聚合逻辑，不触构造依赖
    inspection_result = {"checks": {}, "passed": True, "issues": [], "suggestions": [], "scores": {}}

    inspector._merge_ai_results(
        {
            "worldview": {
                "passed": False,
                "score": 50,
                "issue": "大纲数据缺失，无法验证世界观一致性",
                "suggestion": "建议人工审查",
                "is_exception": True,
            }
        },
        inspection_result,
    )

    assert inspection_result["passed"] is True, "无法验证的数据缺失不得否决章节"
    assert "worldview" not in inspection_result["scores"], "数据缺失维度不得以 50 分计入总分"
    assert "大纲数据缺失" in inspection_result["issues"][0], "降级事实必须留痕可见"


def test_inspect_chapter_accepts_none_task_plan_without_ai_task_crash(monkeypatch):
    inspector = object.__new__(QualityInspector)
    inspector.quality_pass_threshold = 60
    inspector.log_callback = lambda message, level="INFO": None

    monkeypatch.setattr(inspector, "_inspection_header_context", lambda chapter, plan: (True, ""))
    monkeypatch.setattr(inspector, "_run_basic_sync_checks", lambda *args, **kwargs: None)
    monkeypatch.setattr(inspector, "_resolve_inspect_depth", lambda: 3)
    monkeypatch.setattr(inspector, "_run_ai_check_tasks", lambda tasks, rules: {})
    monkeypatch.setattr(inspector, "_merge_enhanced_dimensions", lambda *args: None)
    monkeypatch.setattr(inspector, "_calculate_overall_score", lambda *args, **kwargs: 80.0)
    monkeypatch.setattr(inspector, "_ai_comprehensive_analysis", lambda *args, **kwargs: {})
    monkeypatch.setattr(inspector, "_post_inspection_pipeline", lambda *args: None)
    monkeypatch.setattr(inspector, "_publish_inspection_side_effects", lambda *args: None)

    result = inspector.inspect_chapter(
        content="正文" * 300,
        chapter_num=1,
        quality_rules={"skip_llm_checks": True},
        task_plan=cast(Any, None),
        outline_data=None,
    )

    assert result["chapter"] == 1, "空任务计划不得中断整章质检"
    assert result["ai_analysis"] == {}


def test_build_ai_tasks_none_plan_keeps_skip_llm_audit():
    class _Inspector:
        def _build_ai_check_tasks(self, content, chapter_num, task_plan, outline_data, research, depth):
            assert task_plan == {}
            return {"world": object()}

    inspection_result = {}
    tasks = build_ai_tasks(
        _Inspector(), "正文", 1, cast(Any, None), None, "", cast(Any, 3),
        {"skip_llm_checks": True}, inspection_result,
    )

    assert tasks == {}
    assert inspection_result["not_evaluated"][0]["check"] == "world"


def test_word_count_accepts_numeric_string_rules():
    from core.quality_inspection_runtime import check_word_count

    result = check_word_count("正文" * 600, {"min": "1000", "max": "4000"}, 60)

    assert result["required_min"] == 1000
    assert result["required_max"] == 4000
    assert result["range_status"] == "within_target"


def test_word_count_invalid_rules_fall_back_to_reference_defaults():
    from core.quality_inspection_runtime import check_word_count

    result = check_word_count("正文" * 100, {"min": "bad", "max": None}, 60)

    assert result["required_min"] == 1000
    assert result["required_max"] == 4000
    assert result["range_status"] == "below_target"


def test_real_failure_still_fails_chapter():
    inspector = object.__new__(QualityInspector)
    inspection_result = {"checks": {}, "passed": True, "issues": [], "suggestions": [], "scores": {}}

    inspector._merge_ai_results(
        {"character": {"passed": False, "score": 40, "issue": "主角姓名与设定冲突"}},
        inspection_result,
    )

    assert inspection_result["passed"] is False, "真实不合格仍必须否决"
    assert inspection_result["scores"]["character"] == 40
