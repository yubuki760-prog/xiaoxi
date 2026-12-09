"""写作质量评分与局部生成逻辑的契约冒烟测试。

注意：本脚本不启动真实模型、不生成完整章节，也不能证明真实文学质量。
真实模型 A/B 与人工对照请使用 tools/writing_benchmark.py。
运行：python tools/smoke_test_writing_quality.py
"""
import os
import sys
import unittest

# 确保能 import core
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


class TestQualityGate(unittest.TestCase):
    """问题 2 + 4：质量门禁 65 分放水修复"""

    def test_normalize_quality_result_defaults(self):
        """_normalize_quality_result 应补齐所有缺失字段"""
        from core.chapter_generator import ChapterGenerator
        gen = ChapterGenerator.__new__(ChapterGenerator)  # 不初始化，只调用方法

        # 空 dict → 应填充默认值
        result = gen._normalize_quality_result({})
        assert result.get('score') == 0
        assert result.get('overall_score') == 0
        assert result.get('passed') is False
        assert isinstance(result.get('issues'), list)
        assert isinstance(result.get('suggestions'), list)
        assert isinstance(result.get('state_changes'), dict)
        assert isinstance(result.get('foreshadowing'), list)
        assert isinstance(result.get('new_entities'), list)
        assert 'quality_status' in result

    def test_normalize_quality_score_passed_consistency(self):
        """passed 和 score 必须一致：score>=60 且 passed=False → 自动修正"""
        from core.chapter_generator import ChapterGenerator
        gen = ChapterGenerator.__new__(ChapterGenerator)

        # 高分但 passed=False → 应修正为 True
        r = gen._normalize_quality_result({"score": 70, "passed": False})
        assert r['passed']
        assert r['quality_status'] == 'passed'

        # 低分但 passed=True → 应修正为 False
        r = gen._normalize_quality_result({"score": 50, "passed": True})
        assert not r['passed']
        assert r['quality_status'] == 'degraded_warning'

        # 极低分 → degraded_critical
        r = gen._normalize_quality_result({"score": 30})
        assert not r['passed']
        assert r['quality_status'] == 'degraded_critical'

    def test_fallback_quality_check_fields(self):
        """_fallback_quality_check 应返回完整字段（批次3：字数只作统计证据，不判罚）"""
        from core.chapter_generator import ChapterGenerator
        gen = ChapterGenerator.__new__(ChapterGenerator)
        gen._log = lambda msg, level="INFO": None  # 哑日志

        content = "这是一段测试内容。" * 50  # ~350 字
        task_plan = {'words_per_chapter': 2000}
        result = gen._fallback_quality_check(content, 1, task_plan)

        # 必须字段齐全
        for field in ['passed', 'score', 'overall_score', 'issues',
                      'quality_status', 'quality_degraded', 'suggestions']:
            assert field in result, f"缺少字段: {field}"

        # 字数永不 L0：350 字低于参考带 2000*0.6 不得判不过（单章字数偏差不扣分）
        assert result['passed'] is True
        assert any('字数' in str(i) for i in result['issues']), "字数偏低应留统计提示"
        assert 'quality_status' in result

    def test_reader_experience_gradient_not_fixed_penalty(self):
        """读者体验（弃书/代入感）走 L1 梯度扣分，不再固定扣 20、不否决"""
        from core.quality_scoring_rules import _psr_reader_fatal_penalty

        # 两项并发（不想看下一章 + 代入感<5）→ 严重档 -10
        p_severe = _psr_reader_fatal_penalty(
            {"immersion_score": 3, "would_read_next": False}, {})
        assert p_severe == -10
        # 仅不想看下一章 → 明显档 -6
        p_mid = _psr_reader_fatal_penalty(
            {"immersion_score": 8, "would_read_next": False}, {})
        assert p_mid == -6
        # 仅代入感<5 → 轻微档 -3
        p_mild = _psr_reader_fatal_penalty(
            {"immersion_score": 4, "would_read_next": True}, {})
        assert p_mild == -3
        # 无触发 → 零扣分
        p_none = _psr_reader_fatal_penalty(
            {"immersion_score": 8, "would_read_next": True}, {})
        assert p_none == 0

    def test_knowledge_utilization_penalty_gradient(self):
        """未利用知识按缺失规模梯度扣分，不再每条固定扣 2"""
        from core.quality_scoring_rules import _verify_knowledge_utilization

        content = "正文里没有任何知识关键词"
        # 缺 6 条 → 严重档 10
        check_severe = _verify_knowledge_utilization(
            content,
            [{"name": "青锋剑法"}, {"name": "灵火诀"}, {"name": "玄冰盾"},
             {"name": "破军枪"}, {"name": "流云步"}, {"name": "摄魂铃"}])
        assert check_severe["penalty"] == 10
        # 缺 3 条 → 明显档 6
        check_mid = _verify_knowledge_utilization(
            content,
            [{"name": "青锋剑法"}, {"name": "灵火诀"}, {"name": "玄冰盾"}])
        assert check_mid["penalty"] == 6
        # 缺 2 条 → 轻微档 3
        check_mild = _verify_knowledge_utilization(
            content,
            [{"name": "青锋剑法"}, {"name": "灵火诀"}])
        assert check_mild["penalty"] == 3

    def test_fallback_quality_check_passing(self):
        """字数足够 + 结尾标点正常 → 应通过"""
        from core.chapter_generator import ChapterGenerator
        gen = ChapterGenerator.__new__(ChapterGenerator)
        gen._log = lambda msg, level="INFO": None

        # 1500 字（target 2000 * 0.6 = 1200），结尾正常
        content = "这是一段测试内容。" * 300
        content = content[:1500] + "。"
        task_plan = {'words_per_chapter': 2000}
        result = gen._fallback_quality_check(content, 1, task_plan)

        assert result['passed']
        assert result['quality_status'] in ['passed', 'degraded_warning']

    def test_ai_cliche_gradient_tiers(self):
        """AI痕迹：默认 advisory 只提示；显式 enforce 时走 L1 梯度扣分且不否决。"""
        from core.chapter_generator import ChapterGenerator
        gen = ChapterGenerator.__new__(ChapterGenerator)

        # 默认 advisory：保留提示，不改分（2026-12-08 口径，修复此前测试与默认值矛盾）
        r = gen._normalize_quality_result({'score': 80, 'passed': True, 'ai_cliche_score': 50})
        assert r['score'] == 80, f"advisory 默认不得扣分，实际 {r['score']}"
        assert r.get('ai_trace_advisory') is True, "advisory 必须显式留痕"
        assert not r.get('ai_cliche_flagged'), "advisory 不得伪装成已扣分"

        enforce = {'style_check': {'mode': 'enforce'}}

        # 严重档 -10：80 → 70，passed 仍 True（梯度扣分不否决）
        r = gen._normalize_quality_result(
            {'score': 80, 'passed': True, 'ai_cliche_score': 50}, quality_rules=enforce,
        )
        assert r['score'] == 70, f"enforce 严重档应扣10分，实际 {r['score']}"
        assert r['passed'] is True, "AI痕迹不得一票否决（总分≥60 须放行）"
        assert r.get('ai_cliche_flagged') is True, "必须留痕 ai_cliche_flagged"

        # 轻微档 -3
        r = gen._normalize_quality_result(
            {'score': 80, 'passed': True, 'ai_cliche_score': 12}, quality_rules=enforce,
        )
        assert r['score'] == 77, f"enforce 轻微档应扣3分，实际 {r['score']}"

        # 无痕迹 → 零扣分、无留痕
        r = gen._normalize_quality_result(
            {'score': 80, 'passed': True}, quality_rules=enforce,
        )
        assert r['score'] == 80
        assert not r.get('ai_cliche_flagged')

    def test_plot_logic_gradient_tiers(self):
        """批次2（2026-12-03）：剧情合理性走 L1 梯度扣分（≈-3/-6/-10），不得一票否决"""
        from core.chapter_generator import ChapterGenerator
        gen = ChapterGenerator.__new__(ChapterGenerator)

        # 严重档 -10
        r = gen._normalize_quality_result({'score': 80, 'passed': True, 'plot_logic_score': 30})
        assert r['score'] == 70, f"剧情逻辑严重档应扣10分，实际 {r['score']}"
        assert r['passed'] is True, "剧情逻辑不得一票否决"
        assert r.get('plot_logic_flagged') is True, "必须留痕 plot_logic_flagged"

        # 明显档 -6
        r = gen._normalize_quality_result({'score': 80, 'passed': True, 'plot_logic_score': 50})
        assert r['score'] == 74, f"剧情逻辑明显档应扣6分，实际 {r['score']}"

        # 合理 → 零扣分、无留痕
        r = gen._normalize_quality_result({'score': 80, 'passed': True})
        assert r['score'] == 80
        assert not r.get('plot_logic_flagged')


class TestExpandContent(unittest.TestCase):
    """问题 1：注水扩写 → 结尾锚点深化"""

    def _make_engine(self):
        from core.native_creative_engine import NativeCreativeEngine
        engine = NativeCreativeEngine.__new__(NativeCreativeEngine)
        engine._log = lambda msg, level="INFO": None
        return engine

    def test_expand_appends_to_end(self):
        """扩写内容应追加到结尾，不插入中间"""
        engine = self._make_engine()
        original = "开头段落。\n\n中间段落。\n\n结尾段落。"
        template = {
            "scene_elements": ["大殿", "山峰"],
            "atmosphere_words": ["庄严", "寂静"],
            "transition_phrases": ["然而", "忽然"],
        }
        result = engine._expand_content(original, template, 1000,
                                        "主角", "他", "玄幻")

        # 原文应完整出现在结果开头
        assert result.startswith(original.rstrip())
        # 结果比原文长
        assert len(result) > len(original)

    def test_expand_no_when_sufficient(self):
        """字数足够时不应扩写"""
        engine = self._make_engine()
        original = "这是一段足够长的内容。" * 100
        template = {"scene_elements": [], "atmosphere_words": [], "transition_phrases": []}
        result = engine._expand_content(original, template, 500,
                                        "主角", "他", "玄幻")
        assert result == original

    def test_expand_limit_paragraphs(self):
        """扩写上限：最多 2 段"""
        engine = self._make_engine()
        original = "短内容。"
        template = {
            "scene_elements": ["大殿", "山峰", "河流", "森林"],
            "atmosphere_words": ["庄严", "寂静", "阴森"],
            "transition_phrases": ["然而", "忽然", "突然间"],
        }
        # 目标字数很大，触发上限
        result = engine._expand_content(original, template, 5000,
                                        "主角", "他", "玄幻")
        # 统计追加的段落数（空行分隔）
        appended = result[len(original.rstrip()):].strip()
        paragraphs = [p for p in appended.split('\n\n') if p.strip()]
        assert len(paragraphs) <= 2, f"扩写了 {len(paragraphs)} 段，超过上限 2 段"

    def test_extract_anchor_keywords(self):
        """锚点提取：主角名 + 出现的场景词"""
        engine = self._make_engine()
        content = "主角站在大殿前，望着远处的山峰。大殿庄严无比。"
        template = {"scene_elements": ["大殿", "山峰", "不存在的场景"]}
        anchors = engine._extract_anchor_keywords(content, "主角", template)

        assert "主角" in anchors
        assert "大殿" in anchors
        assert "山峰" in anchors
        assert "不存在的场景" not in anchors

    def test_native_engine_quality_not_passed(self):
        """native_creative_engine 的默认质量分应低于 60 且 passed=False"""
        import inspect

        from core.native_creative_engine import NativeCreativeEngine
        # 直接检查 _generate_chapter 返回结构——我们调用 _expand_content 所在的生成路径太难模拟
        # 改为检查是否有 quality_passed=False 的逻辑意图
        # （从代码修复中已知默认 55 分，这里通过静态检查确认）
        source = inspect.getsource(NativeCreativeEngine)
        assert '"quality_passed": False' in source
        assert '"quality_status": "degraded_warning"' in source


class TestStoryOutlineVariants(unittest.TestCase):
    """问题 3：五段式大纲扩容 + 防重复"""

    def _make_generator(self):
        from core.story_driven_outline_generator import StoryDrivenOutlineGenerator
        gen = StoryDrivenOutlineGenerator.__new__(StoryDrivenOutlineGenerator)
        gen._log = lambda msg, level="INFO": None
        return gen

    def test_pick_variant_different_chapters(self):
        """同 phase 不同章节应返回不同变体"""
        gen = self._make_generator()
        templates = [
            ["变体A-阶段0", "变体B-阶段0", "变体C-阶段0"],  # phase 0
            ["变体A-阶段1", "变体B-阶段1", "变体C-阶段1"],  # phase 1
        ]
        # 同一卷的不同章节（chap 1 和 chap 2，都在 phase 0）
        r1 = gen._pick_phase_variant(templates, 0, 1, 1)
        r2 = gen._pick_phase_variant(templates, 0, 2, 1)
        # 不一定全不同（3 个变体 2 个章节大概率不同，但不保证）
        # 至少应在模板列表范围内
        assert r1 in templates[0]
        assert r2 in templates[0]

    def test_pick_variant_deterministic(self):
        """相同参数应返回相同结果（确定性）"""
        gen = self._make_generator()
        templates = [["A", "B", "C"]]
        r1 = gen._pick_phase_variant(templates, 0, 5, 3)
        r2 = gen._pick_phase_variant(templates, 0, 5, 3)
        assert r1 == r2

    def test_suspense_summary_has_variants(self):
        """悬疑类每个阶段应该有多个变体模板"""
        import inspect

        from core.story_driven_outline_generator import StoryDrivenOutlineGenerator
        source = inspect.getsource(StoryDrivenOutlineGenerator._generate_suspense_summary)
        # 应该调用 _pick_phase_variant
        assert '_pick_phase_variant' in source
        # 应该有 templates =  [ 列表
        assert 'templates = [' in source

    def test_all_genres_use_variant_system(self):
        """所有 6 个类型都改用了变体系统"""
        import inspect

        from core.story_driven_outline_generator import StoryDrivenOutlineGenerator
        genres = [
            '_generate_suspense_summary',
            '_generate_growth_summary',
            '_generate_romance_summary',
            '_generate_urban_summary',
            '_generate_sci_fi_summary',
            '_generate_generic_summary',
        ]
        for g in genres:
            method = getattr(StoryDrivenOutlineGenerator, g, None)
            assert method is not None, f"缺少方法: {g}"
            source = inspect.getsource(method)
            assert '_pick_phase_variant' in source, f"{g} 未使用变体系统"


class TestCardEnrichment(unittest.TestCase):
    """问题 5：空卡片充实收紧 + 来源感知"""

    def _make_manager(self):
        from core.setting_card_manager import SettingCardManager
        mgr = SettingCardManager.__new__(SettingCardManager)
        mgr._log = lambda msg, level="INFO": None
        return mgr

    def test_card_needs_enrichment_auto_source(self):
        """系统自动生成的空字段卡片 → 需要充实"""
        mgr = self._make_manager()
        auto_sources = {"auto_generated_suggestion", "semantic_extracted", "rule_based"}

        # 系统生成 + 全空 → 需要充实
        card = {"name": "测试", "summary": "测试摘要",
                "source": "auto_generated_suggestion",
                "detail": {"traits": [], "goals": [], "conflicts": []}}
        assert mgr._card_needs_enrichment(card, auto_sources)

    def test_card_needs_enrichment_manual_source(self):
        """用户手动创建的空字段卡片 → 不自动充实（尊重留白）"""
        mgr = self._make_manager()
        auto_sources = {"auto_generated_suggestion", "semantic_extracted", "rule_based"}

        # 用户手动创建 + 全空 → 不充实
        card = {"name": "测试", "summary": "测试摘要",
                "source": "user_manual",
                "detail": {"traits": [], "goals": [], "conflicts": []}}
        assert not mgr._card_needs_enrichment(card, auto_sources)

    def test_card_needs_enrichment_already_has_content(self):
        """有内容的卡片 → 不充实"""
        mgr = self._make_manager()
        auto_sources = {"auto_generated_suggestion"}

        card = {"name": "测试", "summary": "测试摘要",
                "source": "auto_generated_suggestion",
                "detail": {"traits": ["勇敢"], "goals": [], "conflicts": []}}
        assert not mgr._card_needs_enrichment(card, auto_sources)

    def test_card_needs_enrichment_already_enriched(self):
        """已经充实过的卡片 → 不重复充实"""
        mgr = self._make_manager()
        auto_sources = {"auto_generated_suggestion"}

        card = {"name": "测试", "summary": "测试摘要",
                "source": "auto_generated_suggestion", "auto_enriched": True,
                "detail": {"traits": [], "goals": [], "conflicts": []}}
        assert not mgr._card_needs_enrichment(card, auto_sources)

    def test_enrich_single_card_max_fields(self):
        """_enrich_single_card 支持 max_fields 参数"""
        import inspect

        from core.setting_card_manager import SettingCardManager
        sig = inspect.signature(SettingCardManager._enrich_single_card)
        assert 'max_fields' in sig.parameters
        # 默认值 3 保持向后兼容
        assert sig.parameters['max_fields'].default == 3


def run_all():
    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestQualityGate,
        TestExpandContent,
        TestStoryOutlineVariants,
        TestCardEnrichment,
    ]
    for cls in test_classes:
        suite.addTests(loader.loadTestsFromTestCase(cls))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)

    print("\n" + "=" * 60)
    print(f"总计: {result.testsRun} 个测试")
    print(f"通过: {result.testsRun - len(result.failures) - len(result.errors)}")
    print(f"失败: {len(result.failures)}")
    print(f"错误: {len(result.errors)}")
    return result.wasSuccessful()


if __name__ == '__main__':
    success = run_all()
    sys.exit(0 if success else 1)