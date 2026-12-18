"""相邻章结尾→开头的场景承接：必须有双侧证据，不用旧引擎分数代替。"""
from __future__ import annotations

import hashlib
import json

from core.adjacent_chapter_review import (
    adjudicate_adjacent_continuity,
    apply_adjacent_continuity_gate,
    load_previous_accepted_body,
)

PREVIOUS = (
    "沈砚秋握紧芯片，后退到操作台边。\n\n"
    "刑警把电磁脉冲枪对准她，冷声道：“交出样本，否则你走不出这里。”"
)
CURRENT = (
    "窗外的雨声骤然远去，工作室里只剩仪器的低频嗡鸣。\n\n"
    "沈砚秋取出芯片，将显影液滴在上面。"
)


def _parsed(*findings):
    return {"reviewed": True, "continuity_breaks": list(findings)}


def _finding(**overrides):
    row = {
        "issue": "上章刑警仍持枪威胁，本章直接只剩主角，未交代离开、被控制或时间跳转",
        "previous_quote": "刑警把电磁脉冲枪对准她",
        "current_quote": "工作室里只剩仪器的低频嗡鸣",
        "severity": "blocking",
        "transition_missing": True,
        "suggestion": "在本章开头补明刑警离开、主角脱身或明确的时间/视角转场。",
    }
    row.update(overrides)
    return row


def test_real_chapter_one_two_break_is_confirmed_with_two_quotes():
    result = adjudicate_adjacent_continuity(
        _parsed(_finding()), CURRENT, PREVIOUS, chapter=2,
    )
    assert result["passed"] is False
    assert len(result["adjacent_continuity_findings"]) == 1
    assert result["unverified_findings"] == []
    inspection = {"checks": {"adjacent_continuity": result}, "issues": []}
    issues = []
    apply_adjacent_continuity_gate(inspection, issues)
    assert any("相邻章承接断裂" in issue for issue in issues)
    assert inspection["adjacent_continuity_findings"]

    from core.chapter_quality_gateway import evaluate_chapter_quality

    decision = evaluate_chapter_quality(
        {"score": 92, "passed": True, "checks": {"adjacent_continuity": result}},
        {}, chapter=2, task_plan={},
    )
    assert decision.passed is False
    assert any("相邻章承接断裂" in item for item in decision.mechanical_issues)


def test_explicit_time_jump_or_departure_is_not_blocking():
    current = "三天后，沈砚秋在安全局档案室醒来。刑警已经没收了她的工具。"
    result = adjudicate_adjacent_continuity(
        _parsed(_finding(current_quote="沈砚秋在安全局档案室醒来")),
        current, PREVIOUS, chapter=2,
    )
    assert result["passed"] is True
    assert result["advisory_findings"] == []
    assert result["adjacent_continuity_findings"] == []


def test_opened_door_and_entered_officers_cannot_reset_to_outside_standoff():
    previous = (
        "沈砚秋还想用报纸遮住培养皿。\n\n"
        "门被猛地撞开了。防暴队员举着盾牌冲入，手电照住她的脸。"
        "中年调查员随后跨过门槛，命令她不许销毁证据。"
    )
    current = (
        "门把手被猛地转动，发出刺耳的金属摩擦声。\n\n"
        "“开门。”门外的声音再次响起，“我们是城市安全局的执法者。”"
    )
    result = adjudicate_adjacent_continuity(
        _parsed(), current, previous, chapter=3,
    )
    assert result["passed"] is False
    assert len(result["adjacent_continuity_findings"]) == 1
    finding = result["adjacent_continuity_findings"][0]
    assert finding["source"] == "deterministic_scene_state"
    assert "门被猛地撞开" in finding["previous_quote"]
    assert "门把手被猛地转动" in finding["current_quote"]


def test_confirmed_scene_reset_rewrite_does_not_attach_old_full_draft():
    from core.chapter_rewrite_guide_feedback import compose_rewrite_feedback

    inspection = {
        "issues": ["相邻章承接断裂：门已被撞开，本章又重新转动门把手"],
        "adjacent_continuity_findings": [{
            "issue": "门已被撞开又退回门外对峙",
            "previous_quote": "门被猛地撞开了。",
            "current_quote": "门把手被猛地转动，调查员仍在门外。",
            "suggestion": "直接写人员已进入后的控制与核验，或给出明确时间/空间转场。",
        }],
    }
    feedback = compose_rewrite_feedback("修正承接断裂", inspection, "旧稿全文：她再次转动门把手。")

    assert "----- 原稿开始 -----" not in feedback
    assert "不附旧稿全文" in feedback
    assert "门被猛地撞开了" in feedback
    assert "明确时间/空间转场" in feedback


def test_opened_door_reset_after_explicit_time_jump_is_not_blocking():
    previous = "门被猛地撞开，调查员冲入室内并控制了沈砚秋。"
    current = (
        "三天后，沈砚秋被带回同一间修复室取证据。"
        "门锁已经更换，新的调查员站在门外敲门。"
    )
    result = adjudicate_adjacent_continuity(
        _parsed(), current, previous, chapter=3,
    )
    assert result["passed"] is True
    assert result["adjacent_continuity_findings"] == []


def test_uniformed_officers_are_not_mistaken_for_surrender_transition():
    previous = "门被猛地撞开，调查员冲入室内。"
    current = (
        "门被撞开了。三个身穿深色制服、头戴战术头盔的人影冲了进来。"
        "她后退一步，手仍按在培养皿边缘。片刻后，门把手被猛地转动，"
        "门外的声音再次响起，仿佛刚才的闯入从未发生。"
    )
    result = adjudicate_adjacent_continuity(_parsed(), current, previous, chapter=3)
    assert result["passed"] is False
    assert result["adjacent_continuity_findings"][0]["source"] == "deterministic_scene_state"


def test_ellipsis_stitched_quote_cannot_confirm_hard_continuity_break():
    previous = "门被撞开，手电照住培养皿。沈砚秋屏住呼吸，瞳孔收缩。门外脚步逼近。"
    current = "门被撞开，强光再次亮起。她站在原地，没有解释上一幕的反应。"
    stitched = "门被撞开，手电照住培养皿……沈砚秋屏住呼吸，瞳孔收缩……"
    result = adjudicate_adjacent_continuity(
        _parsed(_finding(previous_quote=stitched, current_quote=current)),
        current, previous, chapter=3,
    )
    assert result["adjacent_continuity_findings"] == []
    assert result["unverified_findings"]
    assert result["passed"] is True


def test_missing_quote_is_unverified_not_confirmed_or_auto_rewrite():
    result = adjudicate_adjacent_continuity(
        _parsed(_finding(previous_quote="正文里不存在的句子")),
        CURRENT, PREVIOUS, chapter=2,
    )
    assert result["passed"] is True
    assert result["adjacent_continuity_findings"] == []
    assert result["claims_unverified"] is False
    assert result["unverified_findings"]


def test_invalid_response_is_explicitly_unevaluated():
    from core.adjacent_chapter_review import check_adjacent_continuity_ai

    class _Host:
        def _call_model(self, *_args, **_kwargs):
            return {}

    result = check_adjacent_continuity_ai(_Host(), CURRENT, PREVIOUS, 2)
    assert result["not_evaluated"] is True
    assert result["evaluation_status"] == "invalid_response"


def test_previous_body_requires_matching_hash(tmp_path):
    chapter_dir = tmp_path / "02_章节" / "第001章"
    chapter_dir.mkdir(parents=True)
    (chapter_dir / "正文.md").write_text(PREVIOUS, encoding="utf-8")
    (chapter_dir / "chapter_001.json").write_text(json.dumps({
        "content_hash": hashlib.sha256(PREVIOUS.encode("utf-8")).hexdigest(),
    }), encoding="utf-8")
    assert load_previous_accepted_body(str(tmp_path), 2) == PREVIOUS
    (chapter_dir / "正文.md").write_text(PREVIOUS + "被外部修改", encoding="utf-8")
    assert load_previous_accepted_body(str(tmp_path), 2) == ""


def test_chapter_two_prompt_contains_scene_continuation_contract():
    from tests.test_chapter_prompt_weight_reduction import _prompt_generator

    generator = _prompt_generator()
    prompt = generator._build_chapter_prompt(
        2, {"genre": "悬疑", "project_dir": ""},
        {"last_chapter_ending": "刑警举枪要求她交出芯片，对峙尚未结束。"},
        None, {"summary": "继续调查"},
    )
    assert "相邻场景承接硬约束" in prompt
    assert "不得无解释地让其他人与威胁消失" in prompt


def test_chapter_one_prompt_does_not_contain_previous_scene_contract():
    from core.scene_continuity_contract import render_scene_continuation_contract

    assert render_scene_continuation_contract(1) == ""
    assert render_scene_continuation_contract(0) == ""


def test_task_registration_and_required_skip(tmp_path):
    from core.quality_inspection_runtime import build_ai_tasks
    from core.quality_unevaluated_checks import REQUIRED_CHECKS

    class _Inspector:
        def _build_ai_check_tasks(self, *_args):
            return {}

    plan = {"project_dir": str(tmp_path)}
    tasks = build_ai_tasks(_Inspector(), CURRENT, 2, plan, {}, "", 3, {}, {})
    assert "adjacent_continuity" not in tasks  # 无 hash 匹配的上章，不伪造检查
    assert "adjacent_continuity" in REQUIRED_CHECKS
