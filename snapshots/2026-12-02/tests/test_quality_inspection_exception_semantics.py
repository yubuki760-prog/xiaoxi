# -*- coding: utf-8 -*-
"""D16 回归：质检「数据缺失/异常」检查不得把章节判为不合格。

run3/run4 实拍：helpers 调用 inspect_chapter 未传 outline_data → 8 个大纲依赖检查
全部返回 passed=False/score=50/is_exception=True → 每章被系统性地判不合格（合格恒 0/1），
总分被 50 分维度拖低。语义应为：无法验证 ≠ 不合格。
"""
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


def test_real_failure_still_fails_chapter():
    inspector = object.__new__(QualityInspector)
    inspection_result = {"checks": {}, "passed": True, "issues": [], "suggestions": [], "scores": {}}

    inspector._merge_ai_results(
        {"character": {"passed": False, "score": 40, "issue": "主角姓名与设定冲突"}},
        inspection_result,
    )

    assert inspection_result["passed"] is False, "真实不合格仍必须否决"
    assert inspection_result["scores"]["character"] == 40
