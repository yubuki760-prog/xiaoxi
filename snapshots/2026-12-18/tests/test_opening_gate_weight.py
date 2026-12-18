# tests/test_opening_gate_weight.py
# ==============================================================================
# 线B 批4：开篇评分拉权契约测试（权重锁定 + 规则文本唯一源）
# 软约束改造批次2（2026-12-03）：开篇一票否决 → L1 梯度扣分
# ==============================================================================
# 背景：一票否决只允许 L0 六条硬底线（quality_scoring_rules.L0_VETO_RULES）。
# 开篇专项分 <70 只作趋势提示与梯度扣分（轻微/明显/严重 ≈ -3/-6/-10），不否决、不封顶：
#   1. OpeningScorer.score_opening 返回结构携带 below_reference_band 字段（<70 = 低于参考带）
#   2. quality_inspector 开篇专项分低于参考带 → 总评梯度扣分并留痕 opening_flagged，不强制 passed=False
#   3. 权重锁定：钩子强度/读者认知 ≥20 且并列最高档，参考带上沿锁定 70
#   4. quality_scoring_rules 渲染出的打分 prompt 必须含 L0 一票否决规则文本
# ==============================================================================

import os
import sys

import pytest

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

_LONG_CONTENT = "夜色压在城头，火光在风里晃了一下。" * 80  # 远超 300 字下限


class TestOpeningReferenceBandField:
    """score_opening 返回结构必须携带 below_reference_band（低于参考带提示，非否决）字段"""

    def test_short_content_below_band(self):
        from core.opening_scorer import OpeningScorer

        result = OpeningScorer().score_opening(
            content="太短",
            chapter_num=1,
            volume_num=1,
            total_chapters=20,
        )
        # 内容过短 → total_score 40 < 参考带 70 → 标记低于参考带（只提示，不否决）
        assert result.get("below_reference_band") is True, "开篇过短（40分）必须携带 below_reference_band=True"

    def test_non_opening_not_below_band(self):
        from core.opening_scorer import OpeningScorer

        result = OpeningScorer().score_opening(
            content=_LONG_CONTENT,
            chapter_num=5,
            volume_num=2,
            total_chapters=20,
        )
        assert result.get("grade") == "non_opening"
        # 非开篇章节不参与开篇参考带，不得误伤
        assert result.get("below_reference_band") is False, "非开篇结果必须携带 below_reference_band=False（不误伤）"

    def test_band_follows_pass_threshold(self, monkeypatch):
        """below_reference_band 判定必须锚定 OPENING_SCORE_THRESHOLDS['pass']（70），逐分测试边界"""
        from core import opening_scorer as os_mod

        monkeypatch.setattr(os_mod, "SEMANTIC_LLM_LAYER_ENABLED", False)
        scorer = os_mod.OpeningScorer()

        for fixed_score, expect_below in ((69, True), (70, False)):
            monkeypatch.setattr(
                scorer,
                "_merge_scores",
                lambda *a, _s=fixed_score, **k: {
                    "total_score": _s,
                    "dimensions": {},
                    "issues": [],
                },
            )
            result = scorer.score_opening(
                content=_LONG_CONTENT,
                chapter_num=1,
                volume_num=1,
                total_chapters=20,
            )
            assert result["total_score"] == fixed_score
            assert result.get("below_reference_band") is expect_below, (
                f"总分 {fixed_score} 时 below_reference_band 应为 {expect_below}（参考带上沿 70）"
            )


class TestOpeningGradientPenaltyInInspector:
    """quality_inspector 开篇专项分低于参考带 → L1 梯度扣分（不一票否决、不封顶）"""

    @staticmethod
    def _make_inspector():
        from core.quality_inspector import QualityInspector

        qi = QualityInspector()
        # 冻结 LLM 依赖层：规则层/AI 深查均给高分，只留专项评分做变量
        qi._rule_based_opening_check = lambda *a, **k: {
            "passed": True,
            "score": 85,
            "issue": "",
            "suggestion": "",
            "opening_dimensions": {},
        }
        qi._ai_opening_deep_check = lambda *a, **k: {
            "overall_score": 85,
            "main_issue": "",
            "specific_suggestions": [],
            "dimensions": {},
        }
        return qi

    @staticmethod
    def _patch_special(monkeypatch, total_score):
        from core.opening_scorer import OpeningScorer

        monkeypatch.setattr(
            OpeningScorer,
            "score_opening",
            lambda self, **k: {
                "total_score": total_score,
                "grade": "fail" if total_score is not None and total_score < 70 else "non_opening",
                "dimensions": {},
                "issues": [],
                "suggestions": [],
                "red_flags": [],
                "below_reference_band": bool(total_score is not None and total_score < 70),
            },
        )

    def test_special_scorer_receives_genre_and_structured_outline(self, monkeypatch):
        """真实计划常用 genre/结构化 outline；开篇终审不得丢失这两类上下文。"""
        qi = self._make_inspector()
        captured = []

        def _capture_score(self, **kwargs):
            captured.append(kwargs)
            return {
                "total_score": 80,
                "grade": "B",
                "dimensions": {},
                "issues": [],
                "suggestions": [],
                "red_flags": [],
                "below_reference_band": False,
            }

        monkeypatch.setattr("core.opening_scorer.OpeningScorer.score_opening", _capture_score)
        outline = {"summary": "主角雨夜发现旧案血迹", "key_scenes": ["核查现场"]}
        qi._check_opening_quality_ai(
            _LONG_CONTENT,
            1,
            outline,
            {"genre": "都市悬疑", "total_chapters": 20},
        )

        assert len(captured) == 1
        assert captured[0]["genre_tags"] == ["都市悬疑"]
        assert captured[0]["chapter_outline"] is outline

        score_calls = []
        qi._calculate_overall_score = lambda *args, **kwargs: score_calls.append(kwargs) or 80.0
        monkeypatch.setattr(
            "core.quality_inspection_runtime.run_comprehensive_analysis",
            lambda *args, **kwargs: None,
        )
        qi._score_and_analyze(
            _LONG_CONTENT,
            1,
            {"genre": "玄幻", "skip_llm_checks": True},
            outline,
            {"scores": {}},
        )
        assert score_calls[-1]["genre_tags"] == ["玄幻"]

    @pytest.mark.parametrize(
        ("raw_total", "expected"),
        [("20", 20), ("20章", 20), (None, None), ("未知", None), (-1, None)],
    )
    def test_special_scorer_normalizes_total_chapters(self, monkeypatch, raw_total, expected):
        qi = self._make_inspector()
        captured = []

        def _capture_score(self, **kwargs):
            captured.append(kwargs)
            return {
                "total_score": 80,
                "grade": "B",
                "dimensions": {},
                "issues": [],
                "suggestions": [],
                "red_flags": [],
                "below_reference_band": False,
            }

        monkeypatch.setattr("core.opening_scorer.OpeningScorer.score_opening", _capture_score)
        qi._check_opening_quality_ai(
            _LONG_CONTENT,
            1,
            {},
            {"genre": "玄幻", "total_chapters": raw_total, "skip_llm_checks": True},
        )
        assert captured[-1]["total_chapters"] == expected

    def test_opening_task_accepts_none_plan_and_uses_genre(self, monkeypatch):
        qi = self._make_inspector()
        captured = []

        def _calculate(total_chapters, genre_tags):
            captured.append((total_chapters, genre_tags))
            return 3

        monkeypatch.setattr(
            "core.opening_chapter_engine.OpeningChapterEngine.calculate_opening_chapters",
            staticmethod(_calculate),
        )
        tasks = {}
        qi._maybe_add_opening_quality(tasks, _LONG_CONTENT, 1, None, None)
        assert "opening_quality" in tasks

        tasks.clear()
        qi._maybe_add_opening_quality(
            tasks, _LONG_CONTENT, 1, {"genre": "都市悬疑", "total_chapters": 20}, None
        )
        assert captured[-1] == (20, ["都市悬疑"])
        assert "opening_quality" in tasks

    def test_special_below_70_is_gradient_penalty(self, monkeypatch):
        """专项 65 分（轻微档）→ 梯度扣 3 分留痕，不一票否决、不封顶 <70"""
        qi = self._make_inspector()
        self._patch_special(monkeypatch, total_score=75)
        base = qi._check_opening_quality_ai(_LONG_CONTENT, 1, {}, {"genre_tags": []})
        self._patch_special(monkeypatch, total_score=65)

        merged = qi._check_opening_quality_ai(
            _LONG_CONTENT, 1, {}, {"genre_tags": []}
        )
        assert merged.get("opening_flagged") is True, "必须显式留痕 opening_flagged=True"
        assert merged["score"] == base["score"] - 3, "65 分（轻微档）应梯度扣 3 分"
        assert merged["passed"] is True, "梯度扣分不得一票否决（分数 ≥60 须放行）"
        assert merged["score"] >= 70, "不得再封顶 69 伪装不通过"

    def test_special_severe_tier_penalty(self, monkeypatch):
        """专项 55 分（严重档）→ 梯度扣 10 分，仍不否决"""
        qi = self._make_inspector()
        self._patch_special(monkeypatch, total_score=75)
        base = qi._check_opening_quality_ai(_LONG_CONTENT, 1, {}, {"genre_tags": []})
        self._patch_special(monkeypatch, total_score=55)

        merged = qi._check_opening_quality_ai(
            _LONG_CONTENT, 1, {}, {"genre_tags": []}
        )
        assert merged["score"] == base["score"] - 10, "55 分（严重档）应梯度扣 10 分"
        assert merged.get("opening_flagged") is True

    def test_non_opening_special_result_unaffected(self, monkeypatch):
        """专项层判非开篇（total_score=None）→ 不触发扣分，主流程结果不受影响"""
        qi = self._make_inspector()
        self._patch_special(monkeypatch, total_score=None)

        merged = qi._check_opening_quality_ai(
            _LONG_CONTENT, 5, {}, {"genre_tags": []}
        )
        assert merged["passed"] is True, "非开篇结果不得触发扣分否决"
        assert merged["score"] >= 70, "非开篇时融合分不得被压低"
        assert not merged.get("opening_flagged"), "非开篇不得留扣分痕"

    def test_exception_fallback_not_fake_pass(self, monkeypatch):
        """线D：兜底不伪装正常——开篇检查异常时不得返回 passed=True 假正常。"""
        monkeypatch.setattr(
            "core.opening_scorer.OpeningScorer.score_opening",
            lambda self, **k: {"total_score": 85, "below_reference_band": False},
        )
        qi = self._make_inspector()

        def _boom(*a, **k):
            message = "merge boom"
            raise RuntimeError(message)

        monkeypatch.setattr(qi, "_merge_opening_check_results", _boom)
        result = qi._check_opening_quality_ai(_LONG_CONTENT, 1, {}, {"genre_tags": []})
        assert result["passed"] is False, "异常兜底不得伪装正常"
        assert result.get("is_exception") is True
        assert result.get("needs_manual_review") is True


class TestOpeningWeightLock:
    """开篇评分权重锁定契约（钩子/认知 ≥20 最高档，及格线 70 不得漂移）"""

    def test_weights_keys_sum_and_top_tier(self):
        from core.opening_scorer import OPENING_SCORE_WEIGHTS

        assert set(OPENING_SCORE_WEIGHTS) == {
            "hook_strength",
            "reader_cognition",
            "structure_completeness",
            "info_dump_control",
            "no_middle_feeling",
            "cliffhanger_quality",
            "genre_fit",
        }
        assert sum(OPENING_SCORE_WEIGHTS.values()) == 100, "权重总和必须为 100"
        top = max(OPENING_SCORE_WEIGHTS.values())
        assert OPENING_SCORE_WEIGHTS["hook_strength"] >= 20, "钩子强度必须 ≥20（最高档）"
        assert OPENING_SCORE_WEIGHTS["reader_cognition"] >= 20, "读者认知必须 ≥20（最高档）"
        assert OPENING_SCORE_WEIGHTS["hook_strength"] == top
        assert OPENING_SCORE_WEIGHTS["reader_cognition"] == top

    def test_pass_threshold_locked_at_70(self):
        from core.opening_scorer import OPENING_SCORE_THRESHOLDS

        assert OPENING_SCORE_THRESHOLDS["pass"] == 70, "开篇及格线锁定 70（不是 60）"


class TestScoringRulesVetoText:
    """quality_scoring_rules = 一票否决规则文本唯一源，渲染出的 prompt 必须携带"""

    def test_render_prompt_contains_opening_veto_rule(self, monkeypatch):
        import core.config as config_mod
        from core.quality_scoring_rules import render_scoring_prompt

        # 离线打桩：动态画像层 build_profile 会真调 LLM（曾触发外网访问红线），
        # 返回失败让其走 _fallback_profile 保守降级，保证测试零外联可复现。
        monkeypatch.setattr(
            config_mod,
            "call_ollama_safe",
            lambda *a, **k: {"success": False, "content": "", "error": "offline test stub"},
        )

        prompt = render_scoring_prompt(
            _LONG_CONTENT,
            1,
            {"genre_tags": []},
            project_dir="",
        )
        assert "一票否决" in prompt, "打分 prompt 必须含开篇一票否决规则"
        assert "开篇" in prompt, "一票否决规则必须指明开篇场景"


class TestOpeningRewriteBudget:
    """开篇不合格自动重写预算上调：开篇值得更多返工预算（普通章不变）"""

    def test_opening_chapter_budget_upweighted(self):
        from core.ai_controller_helpers import opening_rewrite_budget
        from core.constants import (
            MAX_CHAPTER_GENERATION_RETRIES,
            OPENING_CHAPTER_REWRITE_RETRIES,
        )

        assert OPENING_CHAPTER_REWRITE_RETRIES > MAX_CHAPTER_GENERATION_RETRIES, (
            "开篇重写预算常量必须高于普通章上限 3"
        )
        budget = opening_rewrite_budget(1, {"total_chapters": 20})
        assert budget == OPENING_CHAPTER_REWRITE_RETRIES, "开篇章必须拿到上调后的重写预算"

    def test_non_opening_budget_unchanged(self):
        from core.ai_controller_helpers import opening_rewrite_budget
        from core.constants import MAX_CHAPTER_GENERATION_RETRIES

        budget = opening_rewrite_budget(20, {"total_chapters": 20})
        assert budget == MAX_CHAPTER_GENERATION_RETRIES, "普通章重写预算维持 3 不变"

    def test_generate_loop_uses_budget(self):
        """调用点防删源码断言：重写 while 循环必须使用预算函数，不得一刀切"""
        import inspect

        from core.chapter_quality_gateway import ChapterQualityGateway

        # Task13 后预算由统一质量网关消费，控制器兼容方法只做委托。
        src = inspect.getsource(ChapterQualityGateway.generate_and_inspect)
        assert "opening_rewrite_budget(" in src, "重写循环必须调用 opening_rewrite_budget"
        assert "< MAX_CHAPTER_GENERATION_RETRIES" not in src, "不得再用一刀切上限"
