# tests/test_opening_gate_weight.py
# ==============================================================================
# 线B 批4：开篇评分拉权契约测试（一票否决 + 权重锁定 + 规则文本唯一源）
# ==============================================================================
# 背景：开篇写不好 = 没人看。原 quality_inspector 对开篇专项分 <70 仅"软下修"
# （passed=score>=60 仍可放行 60-69 分），本批改为一票否决：
#   1. OpeningScorer.score_opening 返回结构必须携带 veto 字段（<70 及格线即否决）
#   2. quality_inspector 开篇专项分不及格 → 总评 passed=False 且分数封顶 <70
#   3. 权重锁定：钩子强度/读者认知 ≥20 且并列最高档，及格线锁定 70
#   4. quality_scoring_rules 渲染出的打分 prompt 必须含一票否决规则文本
# ==============================================================================

import os
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

_LONG_CONTENT = "夜色压在城头，火光在风里晃了一下。" * 80  # 远超 300 字下限


class TestOpeningVetoField:
    """score_opening 返回结构必须携带 veto（一票否决）字段"""

    def test_short_content_veto_true(self):
        from core.opening_scorer import OpeningScorer

        result = OpeningScorer().score_opening(
            content="太短",
            chapter_num=1,
            volume_num=1,
            total_chapters=20,
        )
        # 内容过短 → total_score 40 < 及格线 70 → 必须否决
        assert result.get("veto") is True, "开篇过短（40分）必须携带 veto=True"

    def test_non_opening_veto_false(self):
        from core.opening_scorer import OpeningScorer

        result = OpeningScorer().score_opening(
            content=_LONG_CONTENT,
            chapter_num=5,
            volume_num=2,
            total_chapters=20,
        )
        assert result.get("grade") == "non_opening"
        # 非开篇章节不参与开篇闸门，不得误伤
        assert result.get("veto") is False, "非开篇结果必须携带 veto=False（不误伤）"

    def test_veto_follows_pass_threshold(self, monkeypatch):
        """veto 判定必须锚定 OPENING_SCORE_THRESHOLDS['pass']（70），逐分测试边界"""
        from core import opening_scorer as os_mod

        monkeypatch.setattr(os_mod, "SEMANTIC_LLM_LAYER_ENABLED", False)
        scorer = os_mod.OpeningScorer()

        for fixed_score, expect_veto in ((69, True), (70, False)):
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
            assert result.get("veto") is expect_veto, (
                f"总分 {fixed_score} 时 veto 应为 {expect_veto}（及格线 70 一票否决）"
            )


class TestOpeningHardVetoInInspector:
    """quality_inspector 开篇专项分不及格 → 硬否决（不再软下修放行 60-69 分）"""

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
    def _patch_special(monkeypatch, total_score, veto):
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
                "veto": veto,
            },
        )

    def test_special_below_70_is_hard_veto(self, monkeypatch):
        """专项 65 分（原软下修后仍 75 分放行）→ 必须一票否决 passed=False 且分数 <70"""
        qi = self._make_inspector()
        self._patch_special(monkeypatch, total_score=65, veto=True)

        merged = qi._check_opening_quality_ai(
            _LONG_CONTENT, 1, {}, {"genre_tags": []}
        )
        assert merged["passed"] is False, "开篇专项 65 分必须一票否决（passed=False）"
        assert merged["score"] < 70, "一票否决后分数必须封顶 <70（不得回到 75 放行）"
        assert merged.get("opening_veto") is True, "必须显式留痕 opening_veto=True"

    def test_non_opening_special_result_unaffected(self, monkeypatch):
        """专项层判非开篇（total_score=None）→ 不触发否决，主流程结果不受影响"""
        qi = self._make_inspector()
        self._patch_special(monkeypatch, total_score=None, veto=False)

        merged = qi._check_opening_quality_ai(
            _LONG_CONTENT, 5, {}, {"genre_tags": []}
        )
        assert merged["passed"] is True, "非开篇结果不得触发一票否决"
        assert merged["score"] >= 70, "非开篇时融合分不得被压低"

    def test_exception_fallback_not_fake_pass(self, monkeypatch):
        """线D：兜底不伪装正常——开篇检查异常时不得返回 passed=True 假正常。"""
        monkeypatch.setattr(
            "core.opening_scorer.OpeningScorer.score_opening",
            lambda self, **k: {"total_score": 85, "veto": False},
        )
        qi = self._make_inspector()

        def _boom(*a, **k):
            raise RuntimeError("merge boom")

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

        from core.ai_controller_helpers import AIControllerHelperMixin

        src = inspect.getsource(AIControllerHelperMixin._gcb_generate_and_inspect)
        assert "opening_rewrite_budget(" in src, "重写循环必须调用 opening_rewrite_budget"
        assert "< MAX_CHAPTER_GENERATION_RETRIES" not in src, "不得再用一刀切上限"
