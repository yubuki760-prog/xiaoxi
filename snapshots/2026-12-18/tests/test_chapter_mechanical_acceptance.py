"""章节机械验收：视角漂移、中文引号与改写反馈（从 Task7 注册表测试拆出）。"""

from __future__ import annotations

import json

from core.chapter_quality_gateway import evaluate_chapter_quality


def test_first_person_draft_referring_to_protagonist_as_third_person_is_pov_violation():
    content = (
        "我推开面馆的门，雨水顺着衣角滴落。\n\n"
        "主角抬起头，目光越过热气，死死盯住门外的黑影。"
    )
    decision = evaluate_chapter_quality(
        {"score": 95, "passed": True},
        {"content": content},
        task_plan={"narrative_pov": "第一人称限知视角", "main_character": "沈砚舟"},
        chapter=2,
    )
    assert decision.passed is False
    assert "l0_pov_confusion" in decision.l0_violations


def test_broken_chinese_dialogue_quotes_are_mechanical_failure_not_l0():
    content = (
        "“他下车的时候，车轮压过一滩黑水。”老周压低声音。\n\n"
        "“而且……\"主角盯着窗外，“我算过时间。”"
    )
    decision = evaluate_chapter_quality(
        {"score": 95, "passed": True},
        {"content": content},
        task_plan={},
        chapter=2,
    )
    assert decision.passed is False
    assert decision.quality_status == "needs_review"
    assert decision.l0_violations == []
    assert any("引号" in issue for issue in decision.mechanical_issues)


def test_legacy_style_profile_pov_is_used_and_tolerated_cannot_bypass_quote_gate():
    plan = {"writing_style_profile": {"narrative_voice": "第一人称限知视角"}}
    pov = evaluate_chapter_quality(
        {"score": 95, "passed": True},
        {"content": "我看着门口。\n\n主角抬起头。"},
        task_plan=plan, chapter=2,
    )
    assert "l0_pov_confusion" in pov.l0_violations

    ledger_plan = {"setting_ledger": {"writing_style_profile": {"narrative_voice": "第一人称限知"}}}
    ledger_pov = evaluate_chapter_quality(
        {"score": 95, "passed": True},
        {"content": "我推开门。\n\n主角站了起来。"},
        task_plan=ledger_plan, chapter=2,
    )
    assert "l0_pov_confusion" in ledger_pov.l0_violations

    tolerated = evaluate_chapter_quality(
        {"score": 65, "passed": False, "l1_signals": ["style"]},
        {"content": "“引号混排\"\n\n我停在门口。"},
        task_plan={}, chapter=2,
    )
    assert tolerated.passed is False
    assert tolerated.quality_status == "needs_review"


def test_legacy_project_plan_pov_fallback(tmp_path):
    (tmp_path / "project_plan.json").write_text(
        json.dumps({"setting_ledger": {"writing_style_profile": {
            "narrative_voice": "第一人称限知视角",
        }}}, ensure_ascii=False), encoding="utf-8",
    )
    decision = evaluate_chapter_quality(
        {"score": 95, "passed": True},
        {"content": "我推开门。\n\n主角抬起头。"},
        task_plan={"project_dir": str(tmp_path)}, chapter=2,
    )
    assert "l0_pov_confusion" in decision.l0_violations


def test_valid_first_person_and_balanced_quotes_pass_mechanical_gate():
    content = (
        "我推开门，说：“走吧。”\n\n他点头：“好。”\n\n"
        + "我沿着走廊逐一检查门框和地面的痕迹，把看到的细节记在本子上。" * 75
    )
    decision = evaluate_chapter_quality(
        {"score": 95, "passed": True},
        {"content": content},
        task_plan={"narrative_pov": "第一人称", "main_character": "沈砚舟"},
        chapter=2,
    )
    assert decision.passed is True
    assert decision.mechanical_issues == []


def test_gateway_reads_disk_content_into_mechanical_acceptance(tmp_path):
    from core.chapter_quality_gateway import ChapterQualityGateway

    manuscript = tmp_path / "chapter.md"
    manuscript.write_text("“这一句对白跨段\n\n”他继续向前走。", encoding="utf-8")
    controller = type("Controller", (), {"chapter_generator": None, "quality_inspector": None})()
    gateway = ChapterQualityGateway(
        controller=controller, task_plan={"project_dir": str(tmp_path)}, chapter=2,
    )
    generation_res = {"content": "", "filepath": str(manuscript)}
    content, inspection = gateway._inspect(generation_res)
    assert "对白跨段" in content
    assert generation_res["content"] == content
    decision = evaluate_chapter_quality(
        inspection, generation_res, task_plan={}, chapter=2,
    )
    assert decision.passed is False
    assert any("引号" in issue for issue in decision.mechanical_issues)


def test_gateway_normalizes_ascii_dialogue_close_before_inspection(tmp_path):
    from core.chapter_quality_gateway import ChapterQualityGateway

    controller = type("Controller", (), {"chapter_generator": None, "quality_inspector": None})()
    gateway = ChapterQualityGateway(controller=controller, task_plan={}, chapter=2)
    generation_res = {"content": "“这一句引号混排\"他继续向前走。"}
    content, _inspection = gateway._inspect(generation_res)
    assert "”他继续" in content
    assert generation_res["quote_normalization"]["replacements"] == 1
    assert generation_res["quote_normalization"]["before_sha256"]
    assert generation_res["quote_normalization"]["after_sha256"]


def test_mechanical_issues_are_rendered_into_rewrite_feedback():
    from core.chapter_quality_gateway import ChapterQualityGateway

    controller = type("Controller", (), {"chapter_generator": None, "quality_inspector": None})()
    gateway = ChapterQualityGateway(controller=controller, task_plan={}, chapter=2)
    decision = evaluate_chapter_quality(
        {"score": 95, "passed": True},
        {"content": "“这一句引号混排\"\n\n他继续向前走。"},
        task_plan={}, chapter=2,
    )
    guide = gateway._rewrite_guide(
        {"issues": decision.mechanical_issues}, decision, False,
    )
    assert "引号" in guide["rewrite_feedback"]


def test_unclosed_quote_without_mixed_ascii_is_not_hard_failure():
    content = (
        "“这句话作为跨章悬念，暂不闭合。\n\n下一章继续。\n\n"
        + "她沿着走廊逐一检查门框和地面的痕迹，把看到的细节记在本子上。" * 75
    )
    decision = evaluate_chapter_quality(
        {"score": 95, "passed": True}, {"content": content}, task_plan={}, chapter=2,
    )
    assert decision.passed is True
    assert decision.mechanical_issues == []
