# -*- coding: utf-8 -*-
"""批 P1 题材软化契约测试（先 RED 后 GREEN，N4）—— P1a 开篇引擎 + P1b 钩子/首段/章节生成器。

契约：prompt 渲染块不再含"按题材 X 则 Y"的硬编码应对手段——
① 渲染内容只允许来自：项目指导包（guidance_pack）或通用规则；
② 题材标签仅作记录/软标签，不驱动文案分支；
③ 源码级锁定防回潮（设计稿 §4.3）；
④ R4 题材知识不删除：降级为资料库（REFERENCE/资料方法），保留可检索。
"""
import inspect

UNIVERSAL_MILESTONE = "先建立主角的日常和世界观，再引入改变命运的事件"
DEFAULT_IDENTITY = "获得过茅盾文学奖的当代文学大师"


class TestOpeningGuidanceDeGenre:
    """P1a · opening_chapter_engine：题材应对手段 → 指导包优先 + 通用规则兜底。"""

    def test_hook_enhancement_no_genre_branch(self):
        from core.opening_chapter_engine import get_opening_chapter_engine
        out = get_opening_chapter_engine().build_hook_enhancement_guidance(1, genre_tags=["悬疑"])
        # 旧契约（题材硬分支）必须消失
        assert "悬疑/推理类" not in out
        # 新契约：通用推荐
        assert "悬念问题型 + 异常场景型 + 命运转折型" in out

    def test_hook_enhancement_uses_guidance_pack(self):
        from core.opening_chapter_engine import get_opening_chapter_engine
        out = get_opening_chapter_engine().build_hook_enhancement_guidance(
            1,
            genre_tags=["玄幻"],
            guidance_pack={"emphasize": ["冷硬叙事"], "narrative_guidance": ""},
        )
        assert "冷硬叙事" in out
        assert "玄幻/仙侠类" not in out

    def test_opening_guidance_key_focus_from_pack(self):
        from core.opening_chapter_engine import get_opening_chapter_engine
        out = get_opening_chapter_engine().build_opening_guidance(
            1,
            genre_tags=["仙侠"],
            guidance_pack={"emphasize": ["宗门暗流"], "narrative_guidance": ""},
        )
        assert "宗门暗流" in out
        assert "修仙体系展示" not in out
        assert "【题材专项重点】" not in out

    def test_opening_guidance_universal_without_pack(self):
        from core.opening_chapter_engine import get_opening_chapter_engine
        out = get_opening_chapter_engine().build_opening_guidance(1, genre_tags=["仙侠"])
        assert "修仙体系展示" not in out
        assert "【题材专项重点】" not in out

    def test_iron_rules_no_genre_example(self):
        from core.opening_chapter_engine import get_opening_chapter_engine
        out = get_opening_chapter_engine().build_opening_iron_rules(1, genre_tags=["玄幻"])
        assert "林默修炼到一半" not in out
        assert "推荐用【异常场景型】或【命运转折型】开篇" in out

    def test_iron_rules_universal_reminder(self):
        from core.opening_chapter_engine import get_opening_chapter_engine
        out = get_opening_chapter_engine().build_opening_iron_rules(1, genre_tags=["玄幻"])
        assert "玄幻开篇禁忌" not in out
        assert "先抓人，再讲故事" in out

    def test_outline_framework_milestone_universal(self):
        from core.opening_chapter_engine import get_opening_chapter_engine
        fw = get_opening_chapter_engine().build_outline_opening_framework(10, genre_tags=["悬疑"])
        assert fw["first_milestone_type"] == "经典铺垫型"
        assert fw["first_milestone_description"] == UNIVERSAL_MILESTONE


class TestPersonaDeGenre:
    """P1b · generation_hook_engine.SystemPromptEnhancerHook：persona 去题材分支。"""

    def test_persona_no_genre_branch(self):
        from core.generation_hook_engine import SystemPromptEnhancerHook
        out = SystemPromptEnhancerHook()._build_persona_system_prompt("武侠", "")
        assert "金庸级别的武侠小说大师" not in out
        assert "东野圭吾级别的推理悬疑大师" not in out
        assert DEFAULT_IDENTITY in out

    def test_persona_guidance_injected(self):
        from core.generation_hook_engine import SystemPromptEnhancerHook
        out = SystemPromptEnhancerHook()._build_persona_system_prompt(
            "言情",
            "",
            guidance_pack={"character_guidance": "双主角互相制衡，感情线慢热"},
        )
        assert "双主角互相制衡，感情线慢热" in out
        assert "琼瑶级别的言情文学大师" not in out

    def test_persona_execute_loads_pack_from_project(self, tmp_path):
        from core.generation_hook_engine import HookContext, SystemPromptEnhancerHook
        from core.project_guidance_pack import save_guidance_pack
        assert save_guidance_pack(str(tmp_path), {
            "version": 1,
            "genre_label": "科幻",
            "style_keywords": [],
            "user_requests": [],
            "narrative_guidance": "",
            "worldview_guidance": "",
            "character_guidance": "人物指导XYZ",
            "avoid": [],
            "emphasize": [],
            "source": "llm",
            "frozen": True,
        })
        ctx = HookContext(task_plan={"project_dir": str(tmp_path)}, genre="科幻")
        SystemPromptEnhancerHook().execute(ctx)
        assert "人物指导XYZ" in ctx.system_prompt
        assert "刘慈欣级别的硬科幻大师" not in ctx.system_prompt

    def test_persona_reference_preserved(self):
        """R4：题材知识不删除，降级为资料（仅检索，不进生成链）。"""
        from core.generation_hook_engine import SystemPromptEnhancerHook
        hook = SystemPromptEnhancerHook()
        assert hook._get_persona_for_genre("武侠")["identity"] == "金庸级别的武侠小说大师"
        assert hook._get_persona_for_genre("无此题材")["identity"] == DEFAULT_IDENTITY


class TestTechniquesDeGenre:
    """P1b · PreGenerationTechniqueHook：题材技巧 → 指导包叙事指导。"""

    def test_genre_techniques_neutral(self):
        from core.generation_hook_engine import PreGenerationTechniqueHook
        out = PreGenerationTechniqueHook()._get_genre_techniques("武侠")
        assert "【题材技巧：" not in out
        assert out == ""

    def test_genre_techniques_from_pack(self):
        from core.generation_hook_engine import PreGenerationTechniqueHook
        out = PreGenerationTechniqueHook()._get_genre_techniques(
            "科幻", guidance_pack={"narrative_guidance": "叙事指导ABC"}
        )
        assert "叙事指导ABC" in out
        assert "【题材技巧：" not in out

    def test_select_techniques_loads_pack(self, tmp_path):
        from core.generation_hook_engine import HookContext, PreGenerationTechniqueHook
        from core.project_guidance_pack import save_guidance_pack
        assert save_guidance_pack(str(tmp_path), {
            "version": 1,
            "genre_label": "武侠",
            "style_keywords": [],
            "user_requests": [],
            "narrative_guidance": "叙事指导ABC",
            "worldview_guidance": "",
            "character_guidance": "",
            "avoid": [],
            "emphasize": [],
            "source": "llm",
            "frozen": True,
        })
        ctx = HookContext(task_plan={"project_dir": str(tmp_path)}, genre="武侠")
        techs = PreGenerationTechniqueHook()._select_techniques("opening", "武侠", ctx)
        assert any("叙事指导ABC" in t for t in techs)
        assert not any("【题材技巧：" in t for t in techs)

    def test_genre_techniques_reference_preserved(self):
        """R4：题材技巧知识降级为资料库，不得删除。"""
        from core.generation_hook_engine import PreGenerationTechniqueHook
        ref = PreGenerationTechniqueHook.GENRE_TECHNIQUES_REFERENCE
        assert "武侠" in ref and "言情" in ref and "科幻" in ref


class TestHookPriorityUniversal:
    """P1b · FirstParagraphHookRewriter：钩子优先级去题材分支。"""

    def test_hook_priority_universal(self):
        from core.first_paragraph_hook_engine import FirstParagraphHookRewriter as Rewriter
        assert Rewriter.get_hook_priority(["悬疑"]) == Rewriter.DEFAULT_PRIORITY
        assert Rewriter.get_hook_priority(["玄幻", "科幻"]) == Rewriter.DEFAULT_PRIORITY
        assert Rewriter.get_hook_priority(None) == Rewriter.DEFAULT_PRIORITY
        # 副本语义：改返回值不得污染类默认优先级
        out = Rewriter.get_hook_priority(["都市"])
        out.append("mutated")
        assert Rewriter.DEFAULT_PRIORITY == [
            "anomaly", "turning_point", "mystery", "discovery", "conflict", "danger",
        ]

    def test_genre_priority_reference_preserved(self):
        """R4：题材钩子排序知识降级为资料库，不得删除。"""
        from core.first_paragraph_hook_engine import FirstParagraphHookRewriter as Rewriter
        assert "悬疑" in Rewriter.GENRE_PRIORITY
        assert len(Rewriter.GENRE_PRIORITY) >= 13


class TestPronounDirectiveDeGenre:
    """P1b · chapter_generator：代词指令去题材分支（TSF/性转特化中和）。"""

    def test_pronoun_directive_no_genre_branch(self):
        from core.chapter_generator import ChapterGenerator
        out = ChapterGenerator()._ghc_build_pronoun_directive("林默", "", "TSF性转变身文")
        assert "TSF特化" not in out
        assert "生理状态与心理认知" not in out
        assert "林默" in out
        assert "禁止根据姓名猜测性别" in out
        assert "其他角色的代词不得套到主角身上" in out

    def test_pronoun_directive_explicit_pronoun_kept(self):
        """N1：用户显式指定代词 → 代词死锁分支原样保留。"""
        from core.chapter_generator import ChapterGenerator
        out = ChapterGenerator()._ghc_build_pronoun_directive("林默", "她", "TSF性转变身文")
        assert "代词死锁" in out
        assert "【她】" in out


class TestSourceLevelLock:
    """源码级防回潮（设计稿 §4.3）：题材硬文案不得回到生成链。"""

    def test_no_genre_hardcode_in_opening_engine(self):
        from core import opening_chapter_engine
        source = inspect.getsource(opening_chapter_engine)
        for banned in (
            "悬疑/推理类",
            "玄幻/仙侠类",
            "都市/言情类",
            "科幻类：推荐",
            "林默修炼到一半",
            "玄幻开篇禁忌",
            "悬念先行型",
            "【题材专项重点】",
            "【题材适配建议】",
            "【题材提醒】",
        ):
            assert banned not in source, f"题材硬文案回潮：{banned}"

    def test_no_tsf_special_in_chapter_generator(self):
        from core import chapter_generator
        source = inspect.getsource(chapter_generator)
        for banned in ("TSF特化", "男变女", "女变男"):
            assert banned not in source, f"题材硬文案回潮：{banned}"

    def test_no_genre_identity_in_persona_builder(self):
        """persona 构建链不得再引用题材 persona 映射（资料方法除外）。"""
        from core.generation_hook_engine import SystemPromptEnhancerHook
        source = inspect.getsource(SystemPromptEnhancerHook._build_persona_system_prompt)
        assert "_get_persona_for_genre" not in source
        assert "_get_default_persona" in source
