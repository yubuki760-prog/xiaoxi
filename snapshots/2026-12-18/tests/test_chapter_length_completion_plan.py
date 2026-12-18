"""TR-5.2：短章必须形成具体场景补全计划，并保留扩写前后证据。"""
from __future__ import annotations


def short_scene_inspection(status: str = "severe_short") -> dict:
    return {
        "chapter": 19,
        "text_audit": {"length": {
            "status": status, "non_whitespace_chars": 1107,
            "target_range": [2400, 4200], "hard_range": [2160, 4800],
        }},
        "character_focus_context": {"chapters": [
            {"chapter_num": 18, "key_scenes": ["上一章场景"]},
            {
                "chapter_num": 19,
                "summary": "提交四组证据，撤销停赛并完成技术报告备案。",
                "key_scenes": [
                    "听证会现场投影三份曲线，公司代表要求内部核实",
                    "主持人宣布技术报告备案通过，参赛资格即时恢复",
                ],
            },
        ]},
        "issues": ["第19章篇幅：正文1107字，目标2400-4200字，硬范围2160-4800字；severe_short"],
    }


def test_severe_short_rewrite_carries_specific_scene_plan_through_real_composer():
    from core.quality_rewrite_feedback_policy import (
        inspection_for_rewrite,
        length_completion_plan,
    )

    inspection = short_scene_inspection()
    plan = length_completion_plan(inspection)
    assert plan["status"] == "required" and plan["chapter"] == 19
    assert len(plan["scenes"]) == 2

    rewrite = inspection_for_rewrite(inspection)
    feedback = "\n".join(rewrite["issues"])
    assert "听证会现场投影三份曲线" in feedback
    assert "参赛资格即时恢复" in feedback
    assert "具体场景补全计划" in feedback and "不得复述章纲" in feedback
    assert inspection["length_completion_plan"]["status"] == "required"
    assert inspection["rewrite_action"] == "expand_with_chapter_scenes"

    from core.chapter_quality_gateway import ChapterQualityGateway

    class Controller:
        chapter_generator = object()

        @staticmethod
        def _build_chapter_rewrite_feedback(quality):
            from core.chapter_rewrite_feedback_composer import compose_rewrite_feedback

            return compose_rewrite_feedback(quality, extractor=None)

    gateway = ChapterQualityGateway(Controller(), {"task_id": "t"}, chapter=19)
    guide = gateway._rewrite_guide(inspection, None, False, "上一版短章原稿")
    actual_feedback = guide["rewrite_feedback"]
    assert "听证会现场投影三份曲线" in actual_feedback
    assert "参赛资格即时恢复" in actual_feedback
    assert "上一版短章原稿" in actual_feedback


def test_length_complete_chapter_does_not_invent_expansion_plan():
    from core.chapter_length_completion_plan import length_completion_plan

    assert length_completion_plan(short_scene_inspection("within_target")) == {}


def test_rewrite_round_records_expansion_plan_hashes_and_diff():
    from core.chapter_length_completion_plan import length_completion_plan
    from core.chapter_rewrite_convergence import assess_rewrite_round

    before = "初版短章：主角走进听证会现场。"
    after = before + "\n他逐项投影三份心率曲线，公司代表要求内部核实；主持人宣布资格恢复。"
    previous = short_scene_inspection()
    previous["length_completion_plan"] = length_completion_plan(previous)
    result, _improved = assess_rewrite_round(
        previous_content=before, content=after,
        previous_inspection=previous, inspection={"issues": [], "mechanical_issues": []},
        previous_hash="before-hash", current_hash="after-hash",
        previous_l0=set(), current_l0=set(), score_delta=4.0, passed=False,
    )
    evidence = result["expansion_evidence"]
    assert evidence["action"] == "expand_with_chapter_scenes"
    assert evidence["before_hash"] == "before-hash"
    assert evidence["after_hash"] == "after-hash"
    assert evidence["content_changed"] is True
    assert "公司代表要求内部核实" in evidence["diff_excerpt"]
    assert evidence["plan"]["chapter"] == 19


def test_short_chapter_without_outline_marks_plan_unavailable_not_fabricated():
    from core.chapter_length_completion_plan import length_completion_plan

    inspection = short_scene_inspection()
    inspection.pop("character_focus_context")
    plan = length_completion_plan(inspection)
    assert plan["status"] == "outline_unavailable"
    assert plan["scenes"] == []
