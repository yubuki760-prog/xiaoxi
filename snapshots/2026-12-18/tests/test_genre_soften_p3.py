# -*- coding: utf-8 -*-
"""题材软化 P3：C 组（设定/质检）genre 软化契约测试（N4：先 RED 后 GREEN）。

契约：
- 质检题材检查改为「指导包约束检查」（查 avoid/emphasize 遵守）；
- 无指导包 = 数据缺失走 is_exception（D16 不否决）+ N3 显式标注；
- 题材关键词硬编码分支不再驱动质检权重/战力检查（genre 资料检索兜底）；
- 硬编码题材深度/边界卡降级为资料库并软标注（R4/N3）。
"""
import inspect
import unittest
from unittest import mock

from core.quality_inspector import QualityInspector
from core import setting_card_manager as _scm_mod
from core import semantic_setting_classifier as _ssc_mod


def _make_inspector() -> QualityInspector:
    qi = QualityInspector.__new__(QualityInspector)
    qi._log = lambda *a, **k: None
    qi.quality_pass_threshold = 60
    return qi


class TestGuidancePackInspection(unittest.TestCase):
    """质检口径：指导包约束检查 + 无包 is_exception 不否决。"""

    def test_no_pack_returns_is_exception_not_veto(self):
        """无项目指导包 = 数据缺失，走 is_exception，不否决（D16/N3）。"""
        qi = _make_inspector()
        task_plan = {"genre": "都市", "project_dir": ""}
        outline = {"chapters": [{"chapter_num": 1}], "constraints": {}}
        result = qi._check_genre_consistency_ai("正文", task_plan, outline, "")
        self.assertTrue(result.get("is_exception"), "无指导包必须走 is_exception 语义")
        self.assertIn("指导包", result.get("issue", ""), "N3：缺失原因须显式标注")
        self.assertEqual(result.get("guidance_check"), "skipped_no_pack")

    def test_with_pack_checks_avoid_emphasize(self):
        """有指导包时检查 avoid/emphasize 遵守，prompt 以指导包约束为检查对象。"""
        from core.project_guidance_pack import build_fallback_guidance_pack, save_guidance_pack
        import tempfile, os
        pack = build_fallback_guidance_pack("写一本都市故事", genre_label="都市")
        pack["avoid"] = ["禁写A元素"]
        pack["emphasize"] = ["强调B氛围"]
        with tempfile.TemporaryDirectory() as td:
            save_guidance_pack(td, pack)
            qi = _make_inspector()
            captured = {}
            def _fake_call(prompt, *a, **k):
                captured["prompt"] = prompt
                return {"is_consistent": True, "score": 90, "issues": [], "suggestions": []}
            qi._call_model = _fake_call
            task_plan = {"genre": "都市", "project_dir": td}
            outline = {"chapters": [{"chapter_num": 1}], "constraints": {}}
            result = qi._check_genre_consistency_ai("正文", task_plan, outline, "")
            self.assertEqual(result.get("guidance_check"), "checked")
            prompt = captured.get("prompt", "")
            self.assertIn("禁写A元素", prompt, "avoid 项必须进检查对象")
            self.assertIn("强调B氛围", prompt, "emphasize 项必须进检查对象")
            self.assertIn("指导包", prompt)
            self.assertNotIn("是否符合题材约束", prompt, "不再以题材硬约束为口径")


class TestGenreWeightNeutralized(unittest.TestCase):
    """题材关键词硬分支不再驱动质检权重（genre 资料检索兜底）。"""

    def test_unknown_genre_weights_unchanged(self):
        """无 GenreAwareness 资料时权重保持通用值，不按题材关键词改写。"""
        qi = _make_inspector()
        with mock.patch("core.genre_awareness.GenreAwareness.get_instance", side_effect=RuntimeError):
            weights = {"power_level": 0.05, "world": 0.10, "foreshadowing": 0.10}
            qi._apply_genre_weight_overrides(weights, "玄幻")
        self.assertEqual(weights, {"power_level": 0.05, "world": 0.10, "foreshadowing": 0.10})

    def test_no_hardcoded_genre_branch_in_overrides(self):
        """源码锁（调用式）：权重函数内不再含题材关键词硬编码分支。"""
        src = inspect.getsource(QualityInspector._apply_genre_weight_overrides)
        for kw in ("仙侠", "科幻", "日常", "悬疑"):
            self.assertNotIn(kw, src)

    def test_no_hardcoded_genre_branch_in_power_check(self):
        """源码锁（调用式）：战力检查不再按题材关键词硬编码触发。"""
        src = inspect.getsource(QualityInspector._check_power_level_consistency_ai)
        self.assertNotIn('"仙侠"', src)


class TestSettingCardSoftLabel(unittest.TestCase):
    """设定卡：硬编码题材深度/边界卡降级资料库 + 软标注（R4/N3）。"""

    def test_hardcoded_depth_marks_source(self):
        sc = _scm_mod.SettingCardManager.__new__(_scm_mod.SettingCardManager)
        card = {"detail": {}, "relationships": []}
        with mock.patch.object(_scm_mod, "_get_ga", create=True, return_value=None):
            sc._apply_hardcoded_genre_depth(card, {}, "仙侠")
        self.assertEqual(card.get("_source"), "genre_reference_fallback",
                         "N3：资料库兜底必须显式标注来源")

    def test_fallback_boundary_card_is_soft_label(self):
        """题材边界卡软化：只作软标签记录，不再硬性禁止切换题材。"""
        sc = _scm_mod.SettingCardManager.__new__(_scm_mod.SettingCardManager)
        cards = []
        sc._add_fallback_cards(cards, {"user_prompt": "写故事"}, "都市")
        genre_cards = [c for c in cards if "题材" in str(c.get("name", ""))]
        self.assertTrue(genre_cards)
        joined = " ".join(str(c.get("summary", "")) for c in genre_cards)
        self.assertNotIn("不得无依据切换题材", joined)
        self.assertIn("软标签", joined)


class TestClassifierReferenceData(unittest.TestCase):
    """语义分类器：硬编码题材调整表降级为模块级资料库常量（R4）。"""

    def test_reference_constant_exists(self):
        self.assertTrue(hasattr(_ssc_mod, "_GENRE_REFERENCE_CLASSIFICATION_BOOST"))
        src = inspect.getsource(_ssc_mod.SemanticSettingClassifier._apply_genre_context_adjustment)
        self.assertNotIn("_fallback_adjustments = {", src, "内联硬编码表须迁移为资料库常量")


if __name__ == "__main__":
    unittest.main()
