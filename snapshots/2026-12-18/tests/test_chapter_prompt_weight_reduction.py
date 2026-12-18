"""N2 正文 prompt 减重：默认去节奏/情感模板，事实与伏笔不得丢失；shadow 只记录。"""

import pytest

from core.chapter_generator import ChapterGenerator
from core.narrative_contract import build_arc_contract, build_chapter_contract
from core.prose_prompt_audit import audit_prompt_blocks


def _arc():
    return {
        "summary": "主角核查旧记录",
        "pacing": "fast",
        "emotional_target": {"tension_target": 0.8},
        "conflict_target": {"main": "门卫阻拦"},
        "phase_note": "推荐节奏：前半日常，后半反转；张力 80%",
        "turning_point": {"description": "发现工牌过期"},
    }


def test_chapter_contract_omits_default_style_but_keeps_plot_and_facts():
    text = build_chapter_contract(
        arc_state=_arc(),
        memory_state={"facts": ["主角仍持有旧工牌"]},
        seeds=[{"id": "fs1", "description": "旧工牌的来源未解释", "status": "open"}],
        current_chapter=3,
    )
    assert "主角核查旧记录" in text
    assert "门卫阻拦" in text
    assert "发现工牌过期" in text
    assert "旧工牌" in text
    assert "fs1" in text or "旧工牌的来源" in text
    assert "节奏倾向" not in text
    assert "情感落点" not in text
    assert "阶段感知" not in text
    assert "一章结束时" not in text
    assert "事实与因果边界" in text


def test_explicit_style_guidance_keeps_legacy_arc_behavior():
    text = build_arc_contract(_arc(), include_style_guidance=True)
    assert "节奏倾向" in text
    assert "情感落点" in text
    assert "阶段感知" in text
    assert "一章结束时" in text


def _prompt_generator():
    generator = ChapterGenerator()
    generator._bcp_opening_iron_rules = lambda *args: None
    generator._bcp_opening_guidance = lambda *args: None
    generator._bcp_writing_context_contract = lambda *args: None
    generator._bcp_character_state = lambda *args: None
    generator._bcp_project_guidance = lambda *args: None
    generator._bcp_narrative_contract = lambda *args: None
    generator._verify_author_directive_prompt = lambda *args: None
    generator._format_context_summary = lambda *args, **kwargs: "上一章事实"
    return generator


def test_prompt_shadow_audit_records_source_priority_chars_without_changing_prompt():
    generator = _prompt_generator()
    task_plan = {"genre": "都市", "project_dir": ""}
    before = generator._build_chapter_prompt(2, task_plan, {}, None, {"summary": "本章核查记录", "title": "核查"})
    generator._prompt_shadow_audit = True
    after = generator._build_chapter_prompt(2, task_plan, {}, None, {"summary": "本章核查记录", "title": "核查"})
    assert before == after
    report = generator._last_prompt_block_audit
    assert report["mode"] == "shadow"
    assert report["prompt_sha256"]
    assert report["total_chars"] == len(after)
    sources = {block["source"] for block in report["blocks"]}
    assert "chapter_outline" in sources
    assert "previous_summary" in sources
    assert "world_constraints" in sources
    assert "creative_autonomy_charter" in sources
    assert all(block["chars"] >= 0 and block["sha256"] for block in report["blocks"])
    assert [block["priority"] for block in report["blocks"]] == sorted(block["priority"] for block in report["blocks"])


def test_prompt_block_classifier_marks_author_and_fact_priority():
    report = audit_prompt_blocks([
        "【作者明确表达要求·仅在所示范围生效】\nad_1 少用比喻",
        "【本章核心大纲】\n标题：测试",
        "【前情提要】\n事实不变",
        "【创作自主权宪章】\n保持自洽",
    ])
    by_source = {block["source"]: block for block in report["blocks"]}
    assert by_source["author_directives"]["priority"] == 0
    assert by_source["chapter_outline"]["priority"] == 10
    assert by_source["previous_summary"]["priority"] == 20
    assert by_source["creative_autonomy_charter"]["priority"] == 90
    assert report["total_chars"] > 0
    assert report["unclassified_count"] == 0
    assert "raw_prompt" not in report


def test_exact_duplicate_detection_does_not_claim_semantic_duplication():
    report = audit_prompt_blocks([
        "【前情提要】\n相同事实",
        "【前情提要】\n相同事实",
        "【前情提要】\n不同事实，但措辞相近",
        "",
    ])
    assert report["exact_duplicate_block_count"] == 1
    assert report["exact_duplicate_groups"][0]["positions"] == [0, 1]
    assert "semantic_duplicate_groups" not in report


def test_stale_previous_summary_is_explicitly_marked_not_current_fact():
    generator = _prompt_generator()
    generator._format_context_summary = ChapterGenerator._format_context_summary.__get__(generator)
    text = generator._format_context_summary({
        "previous_summaries": [{
            "chapter": 1,
            "summary": "旧摘要中的关键事实",
            "projection_status": "stale",
            "summary_usable_as_current": False,
            "accepted_hash": "new",
            "source_hash": "old",
        }],
    }, chapter_num=2)
    assert "旧摘要中的关键事实" in text
    assert "不得当作最新事实" in text
    current = generator._format_context_summary({
        "previous_summaries": [{"chapter": 1, "summary": "已重建摘要", "projection_status": "current", "summary_usable_as_current": True}],
    }, chapter_num=2)
    assert "不得当作最新事实" not in current


def test_legacy_default_profile_not_in_prompt_but_author_profile_survives():
    generator = _prompt_generator()
    plan = {
        "genre": "都市",
        "style": "自然流畅",
        "writing_style_profile": "默认平铺直叙，关键剧情采用高光微操；必须严格模仿写作风格画像",
    }
    prompt = generator._build_chapter_prompt(2, plan, {}, None, {"summary": "核查"})
    assert "默认平铺直叙" not in prompt
    assert "高光微操" not in prompt
    assert "必须严格模仿写作风格画像" not in prompt
    explicit = dict(plan, _style_sources={"writing_style_profile": {"source": "author_explicit"}})
    author_prompt = generator._build_chapter_prompt(2, explicit, {}, None, {"summary": "核查"})
    assert "作者确认的风格画像" in author_prompt
    assert "高光微操" in author_prompt


def test_real_legacy_project_shadow_has_no_unclassified_or_inject_errors():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    project = root / "test_output/_iso50w/novel_projects/玄幻_作品_f2eaf87f1ed2"
    if not project.exists():
        pytest.skip("留存玄幻工程不在当前环境")
    generator = ChapterGenerator()
    generator.task_plan = {"project_dir": str(project), "genre": "玄幻"}
    prompt = generator._build_chapter_prompt(
        chapter_num=2,
        task_plan={"project_dir": str(project), "genre": "玄幻", "prompt_shadow_audit": True},
        context={"previous_summaries": [{"chapter": 1, "summary": "第一章摘要"}]},
        chapter_outline={"title": "禁地", "summary": "核查陨星残片"},
    )
    report = generator._last_prompt_block_audit
    assert report["unclassified_count"] == 0
    assert report["total_chars"] == len(prompt)
    assert report["exact_duplicate_block_count"] == 0
    assert not getattr(generator, "_author_directive_inject_errors", [])
    assert "每章设置明确小目标与章末悬念钩子" not in prompt
    assert "避免一次性倾倒修仙世界观设定" not in prompt
