# -*- coding: utf-8 -*-
"""批B 场景级结构校验测试（L1 趋势判定，不否决）。

覆盖：场景骨架（目标→冲突→结果）/ 麦基鸿沟（期望-结果落差）/
结果后置承接提示 / 慢热抒情豁免不误杀 / 骨架占比趋势口径 / 软约束文案无硬命令词。
"""
import inspect
import re
import unittest

from core.narrative_structure_engine import (
    SceneStructureAnalyzer,
    SceneStructureReport,
    get_scene_structure_analyzer,
)
from core.unified_quality_pipeline import (
    IssueSeverity,
    QualityEvaluationStrategy,
    SceneStructureStrategy,
    UnifiedQualityPipeline,
)

# 样例文本（信号词确定性命中）
SCENE_FULL = "林远下定决心，要找到失踪的妹妹。但是守卫突然拦住了他，拒绝放行。最终他只得离开，计划落空。"
SCENE_NO_CONFLICT = "林远下定决心要找到妹妹，几经辗转，最终他成功带回了她。"
SCENE_GAP = "他满心期待着凯旋归来，没想到却被押进了地牢。"
SCENE_DEFERRED = "林远打定主意，今夜就要潜入地牢。火把的光在甬道尽头晃动，难道说……"
SCENE_LYRIC = "月光洒在窗台上，她静静坐着，回忆如水般漫过心头，温情而宁静。"

HARD_WORDS = re.compile(r"必须|每章至少|不少于")


class TestSceneSkeleton(unittest.TestCase):
    """场景骨架判定。"""

    def test_skeleton_complete_scene(self):
        analyzer = SceneStructureAnalyzer()
        report = analyzer.analyze(SCENE_FULL, chapter_num=1)
        self.assertEqual(len(report.scenes), 1)
        scene = report.scenes[0]
        self.assertTrue(scene.has_goal)
        self.assertTrue(scene.has_conflict)
        self.assertTrue(scene.has_result)
        self.assertTrue(scene.skeleton_complete)
        self.assertEqual(report.complete_ratio, 1.0)

    def test_missing_conflict_flagged_not_rejected(self):
        analyzer = SceneStructureAnalyzer()
        report = analyzer.analyze(SCENE_NO_CONFLICT, chapter_num=1)
        scene = report.scenes[0]
        self.assertFalse(scene.has_conflict)
        self.assertFalse(scene.skeleton_complete)
        self.assertLess(report.complete_ratio, 1.0)
        # L1 趋势提示存在，但不判罚
        self.assertTrue(any("骨架" in n for n in report.trend_notes))

    def test_scene_split_by_separator(self):
        analyzer = SceneStructureAnalyzer()
        report = analyzer.analyze(SCENE_FULL + "\n***\n" + SCENE_GAP, chapter_num=2)
        self.assertEqual(len(report.scenes), 2)


class TestMcKeeGap(unittest.TestCase):
    """麦基「期望-结果落差」（鸿沟）。"""

    def test_gap_detected(self):
        analyzer = SceneStructureAnalyzer()
        report = analyzer.analyze(SCENE_GAP, chapter_num=3)
        self.assertTrue(report.scenes[0].has_gap)

    def test_no_gap_is_trend_only(self):
        analyzer = SceneStructureAnalyzer()
        report = analyzer.analyze(SCENE_FULL, chapter_num=3)
        self.assertFalse(report.scenes[0].has_gap)
        # 无落差只记趋势，不否决（报告无判罚字段，逐字校验提示语为三段句式参考带）
        for note in report.trend_notes:
            self.assertIn("参考带", note)
            self.assertIn("容忍豁免", note)


class TestResultDeferred(unittest.TestCase):
    """结果后置纪律（结果放下一章开头，不为卡字数破坏结构）。"""

    def test_deferred_result_flagged(self):
        analyzer = SceneStructureAnalyzer()
        report = analyzer.analyze(SCENE_DEFERRED, chapter_num=4)
        scene = report.scenes[0]
        self.assertTrue(scene.result_deferred)
        self.assertTrue(any("承接" in n for n in report.trend_notes))

    def test_normal_result_not_deferred(self):
        analyzer = SceneStructureAnalyzer()
        report = analyzer.analyze(SCENE_FULL, chapter_num=4)
        self.assertFalse(report.scenes[0].result_deferred)


class TestExemption(unittest.TestCase):
    """慢热/抒情豁免联动（多样性即质量，不压同质）。"""

    def test_lyric_exemption_not_penalized(self):
        analyzer = SceneStructureAnalyzer()
        report = analyzer.analyze(SCENE_LYRIC, chapter_num=5, exemption_tag="抒情章")
        self.assertTrue(report.exempted)
        self.assertEqual(report.exemption_tag, "抒情章")
        # 豁免场景不产骨架缺口提示（不误杀慢热/抒情）
        for note in report.trend_notes:
            self.assertNotIn("骨架完整场景占比", note)

    def test_no_exemption_still_prompts(self):
        analyzer = SceneStructureAnalyzer()
        report = analyzer.analyze(SCENE_LYRIC, chapter_num=5, exemption_tag="")
        self.assertFalse(report.exempted)
        self.assertTrue(any("骨架" in n for n in report.trend_notes))


class TestTrend(unittest.TestCase):
    """骨架完整场景占比趋势口径（复用 repetition_ratio 式量化）。"""

    def test_skeleton_trend_up(self):
        analyzer = SceneStructureAnalyzer()
        analyzer.analyze(SCENE_LYRIC, chapter_num=1)                 # 占比 0.0
        analyzer.analyze(SCENE_NO_CONFLICT, chapter_num=2)           # 占比 0.0（缺冲突）
        analyzer.analyze(SCENE_FULL + "\n***\n" + SCENE_GAP, chapter_num=3)  # 占比约 0.5
        analyzer.analyze(SCENE_FULL, chapter_num=4)                  # 占比 1.0
        self.assertEqual(analyzer.get_skeleton_trend(), "上升")

    def test_trend_needs_samples(self):
        analyzer = SceneStructureAnalyzer()
        self.assertEqual(analyzer.get_skeleton_trend(), "样本不足")


class TestPipelineIntegration(unittest.TestCase):
    """进 unified_quality_pipeline：L1 只提不判。"""

    def test_strategy_is_evaluatable(self):
        strategy = SceneStructureStrategy()
        self.assertIsInstance(strategy, QualityEvaluationStrategy)
        result = strategy.evaluate(SCENE_NO_CONFLICT, {"chapter_num": 6})
        self.assertTrue(result.passed)
        self.assertTrue(result.issues)
        for issue in result.issues:
            self.assertIn(issue.severity, (IssueSeverity.INFO, IssueSeverity.MINOR,
                                           IssueSeverity.MODERATE))

    def test_strategy_registered_in_builtin(self):
        pipeline = UnifiedQualityPipeline()
        pipeline.initialize()
        self.assertIn("scene_structure", pipeline._strategies)

    def test_exemption_context_flows_to_strategy(self):
        strategy = SceneStructureStrategy()
        result = strategy.evaluate(SCENE_LYRIC, {"chapter_num": 7,
                                                 "exemption_tag": "抒情章"})
        self.assertTrue(result.passed)
        for issue in result.issues:
            self.assertNotIn("骨架完整场景占比", issue.description)


class TestSoftConstraintCopy(unittest.TestCase):
    """软约束红线：新写文案/代码无硬命令字面。"""

    def test_no_hard_command_words(self):
        for cls in (SceneStructureAnalyzer, SceneStructureStrategy):
            src = inspect.getsource(cls)
            self.assertIsNone(HARD_WORDS.search(src),
                              f"{cls.__name__} 含硬命令字面")


if __name__ == "__main__":
    unittest.main()
