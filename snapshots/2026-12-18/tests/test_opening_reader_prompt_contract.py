"""首章读者认知必须进入实际正文提示；后续章节不重复注入。"""
from core.chapter_generator import ChapterGenerator


def _generator():
    generator = ChapterGenerator()
    for name in (
        "_bcp_opening_iron_rules", "_bcp_writing_context_contract",
        "_bcp_character_state", "_bcp_project_guidance", "_bcp_narrative_contract",
        "_verify_author_directive_prompt",
    ):
        setattr(generator, name, lambda *args: None)
    generator._format_context_summary = lambda *args, **kwargs: "无前情"
    return generator


def test_first_chapter_prompt_keeps_reader_cognition_and_confirmed_identity():
    generator = _generator()
    plan = {
        "genre": "近未来都市悬疑", "project_dir": "",
        "main_character": "沈砚秋", "main_character_pronoun": "她",
        "narrative_pov": "第三人称限知",
        "world_type": "近未来都市，旧物修复与异常感知并存",
    }
    prompt = generator._build_chapter_prompt(1, plan, {}, None, {"summary": "修复怀表时发现异常"})
    assert "开篇读者认知底线" in prompt
    assert "沈砚秋" in prompt and "她" in prompt
    assert "第三人称限知" in prompt
    assert "旧物修复" in prompt
    assert "主角是谁" in prompt and "当前处境" in prompt
    assert "时代/地点" in prompt and "当前目标" in prompt


def test_first_chapter_contract_bans_meta_narration_and_waiting_padding():
    generator = _generator()
    prompt = generator._build_chapter_prompt(
        1, {"genre": "都市", "project_dir": ""}, {}, None, {"summary": "发现异常"},
    )
    assert "故事才刚刚开始" in prompt
    assert "原地等待" in prompt
    assert "新问题" in prompt or "行动方向" in prompt


def test_later_chapter_does_not_inject_first_chapter_cognition_checklist():
    generator = _generator()
    prompt = generator._build_chapter_prompt(2, {"genre": "都市", "project_dir": ""}, {}, None, {"summary": "继续调查"})
    assert "开篇读者认知底线" not in prompt


def test_restart_at_chapter_five_does_not_reinject_opening_checklist():
    generator = _generator()
    prompt = generator._build_chapter_prompt(
        5, {"genre": "都市", "project_dir": "", "main_character": "沈砚秋"},
        {"previous_context": "第4章已获得证据"}, None, {"summary": "继续核查旧案"},
    )
    assert "开篇读者认知底线" not in prompt
    assert "第4章已获得证据" in prompt or "前情提要" in prompt


def test_arc_identity_contract_only_for_real_first_chapter():
    from core.plot_arc_generator import PlotArcGenerator

    generator = object.__new__(PlotArcGenerator)
    for chapter, expected in ((1, True), (2, False), (5, False)):
        parts = []
        plan = {
            "main_character": "沈砚秋", "main_character_pronoun": "她",
            "start_chapter": chapter, "narrative_pov": "第三人称限知",
        }
        generator._bc_opening_guide(parts, plan, True, True)
        prompt = "\n".join(parts)
        assert ("开篇读者认知底线" in prompt) is expected, chapter
        assert "权威主角：沈砚秋" in prompt


def test_first_chapter_contract_is_not_duplicated_in_normal_prompt():
    generator = _generator()
    plan = {"genre": "都市", "project_dir": "", "main_character": "沈砚秋",
            "main_character_pronoun": "她"}
    prompt = generator._build_chapter_prompt(1, plan, {}, None, {"summary": "发现异常"})
    assert prompt.count("【开篇读者认知底线】") == 1


def test_arc_never_replaces_whole_first_paragraph_with_detached_hook(monkeypatch):
    from core.plot_arc_generator import PlotArcGenerator

    generator = object.__new__(PlotArcGenerator)
    calls = []
    generator._log = lambda *args, **kwargs: calls.append(args)
    generator._call_llm_for_continuation = lambda *args, **kwargs: (
        "第一段原本建立沈砚秋在修复室的处境。\n\n" + "第二段推进案件线索。\n\n"
        + "第三段留下新的问题。\n\n" + "第四段继续行动。"
    ) * 80
    import core.first_paragraph_hook_engine as hook_engine

    def forbidden(**kwargs):
        raise AssertionError("生产弧路径不得独立生成首段后移植到整章")

    monkeypatch.setattr(hook_engine.FirstParagraphHookFixer, "fix_first_paragraph", forbidden)
    arc = {"summary": "沈砚秋修复旧物并发现线索", "key_events": ["发现线索", "主动查证"]}
    result = generator.generate_plot_arc(
        {"main_character": "沈砚秋", "main_character_pronoun": "她",
         "words_per_chapter": 2500, "genre": "悬疑"},
        arc, start_chapter_num=1, target_total_words=2500,
    )
    assert result.success
    assert result.hook_fix_info is None
    assert all("智能义眼" not in chapter for chapter in result.chapters)


def test_flow_hook_application_is_disabled(monkeypatch):
    import core.first_paragraph_hook_engine as hook_engine
    from core.plot_flow_session import PlotFlowSession

    def forbidden(**kwargs):
        raise AssertionError("Flow 路径不得独立生成首段后移植")

    monkeypatch.setattr(hook_engine.FirstParagraphHookFixer, "fix_first_paragraph", forbidden)
    session = object.__new__(PlotFlowSession)
    session._start = 1
    session._chapters = [{"content": "原正文"}]
    session._apply_first_chapter_hook()
    assert session._chapters[0]["content"] == "原正文"
