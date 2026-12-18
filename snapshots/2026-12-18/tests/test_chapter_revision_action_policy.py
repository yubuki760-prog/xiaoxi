"""反复抽象问题必须转成可执行的剧情修订动作。"""
from __future__ import annotations

from core.chapter_rewrite_guide_feedback import compose_rewrite_feedback


def test_passive_agency_issue_becomes_observable_rewrite_actions():
    inspection = {"issues": [
        "主角在审讯和拖拽中，未对指控或证据解释进行查证、反驳或主动核实，"
        "而是直接陷入绝望接受现状",
    ]}
    feedback = compose_rewrite_feedback("原问题", inspection, "旧稿正文")
    assert "主动核验或反制" in feedback
    assert "核对时间/编号/痕迹/证词" in feedback
    assert "输出前检查" in feedback
    assert feedback.index("原稿结束") < feedback.index("输出前检查")


def test_destroying_evidence_is_not_mistaken_for_active_verification():
    inspection = {"issues": [
        "主角第一反应是计算如何最大化销毁违禁品，而非验证系统生成的内容或主动查证真相，"
        "违反主角主动查证要求",
    ]}
    feedback = compose_rewrite_feedback("原问题", inspection, "旧稿正文")
    assert "销毁试剂、逃跑、对抗或隐藏证物本身不等于查证" in feedback
    assert "核对时间/编号/痕迹/证词" in feedback


def test_future_resource_removal_gets_recovery_path_instruction():
    inspection = {"issues": [
        "章纲越界：第5章核心事件被提前兑现；后续依赖：关键道具在本章被没收销毁",
    ]}
    feedback = compose_rewrite_feedback("原问题", inspection, "旧稿正文")
    assert "后续章节资源边界" in feedback
    assert "取回路径" in feedback


def test_premature_core_discovery_gets_specific_rollback_instruction():
    inspection = {"issues": [
        "章纲越界：提前兑现或破坏第2章核心事件：林默调出原始登记簿并确认流水号冲突；"
        "后续依赖：第2章据此发现签名的核心行动已被提前完成；原文：中间这个条目流水号不对。",
    ]}
    feedback = compose_rewrite_feedback("原问题", inspection, "旧稿正文")
    assert "提前兑现的实质发现" in feedback
    assert "原始登记簿" in feedback or "流水号" in feedback
    assert "只保留调档决定" in feedback or "尚未取得" in feedback


def test_unrelated_feedback_is_not_overloaded_with_action_checklist():
    feedback = compose_rewrite_feedback(
        "补足篇幅", {"issues": ["本章低于目标字数"]}, "旧稿正文",
    )
    assert "主动核验或反制" not in feedback
    assert "后续章节资源边界" not in feedback
    assert "输出前检查" not in feedback


def test_missing_verification_action_is_detected_only_when_required():
    from core.chapter_revision_action_policy import verification_action_missing

    plan = {"core_details": ["一句话故事：修复师发现线索，并主动查证"]}
    empty = "她反复否认，又砸碎试管，随后威胁对方，最后拉闸制造混乱。" * 8
    verified = "她核对编号，发现封条时间与记录仪不一致，据此要求查看原始记录。" * 8
    assert verification_action_missing(empty, plan) is True
    assert verification_action_missing(verified, plan) is False
    assert verification_action_missing(empty, {}) is False

    from core.chapter_quality_gateway import evaluate_chapter_quality

    inspection = {
        "passed": True, "overall_score": 90, "coverage": 1.0,
        "score_basis": "evaluated", "issues": [], "l0_violations": [],
    }
    decision = evaluate_chapter_quality(
        inspection, {"content": empty}, task_plan=plan, chapter=3,
    )
    assert decision.passed is False
    assert decision.disposition.value == "retried"
    assert any("主动查证要求未落实" in item for item in decision.mechanical_issues)
    feedback = compose_rewrite_feedback("原问题", inspection, empty)
    assert "销毁试剂、逃跑、对抗或隐藏证物本身不等于查证" in feedback


def test_log_reading_and_timestamp_discovery_count_as_verification_chain():
    from core.chapter_revision_action_policy import verification_action_missing

    plan = {"core_details": ["一句话故事：修复师发现线索，并主动查证"]}
    real_chain = (
        "她迅速瞥了一眼屏幕上滚动的日志代码。那些原本被隐藏的矛盾点在数据流中暴露无遗——"
        "受害者的死亡时间与现场指纹采集的时间戳存在微秒级偏差，"
        "偏差的方向指向实验室内部的一个监控死角。"
    )
    assert verification_action_missing(real_chain, plan) is False
    from core.chapter_revision_action_policy import verification_generation_failure

    assert verification_generation_failure(real_chain, plan, True) == ""

    destruction_only = (
        "她砸碎试管并把试剂倒进下水道，随后删除记录、烧掉档案，"
        "发现门外的脚步声越来越近，于是拿起武器准备逃跑。"
    )
    assert verification_action_missing(destruction_only, plan) is True


def test_proactive_story_requirement_only_when_explicitly_requested():
    from core.chapter_revision_action_policy import proactive_story_requirement

    assert "主动查证" in proactive_story_requirement({
        "core_details": ["一句话故事：修复师发现线索，并主动查证"],
    })
    requirement = proactive_story_requirement({
        "core_details": ["一句话故事：修复师发现线索，并主动查证"],
    })
    assert "至少获得并核验一条新信息" in requirement
    assert "改变她的下一步" in requirement
    assert proactive_story_requirement({"core_details": ["都市悬疑故事"]}) == ""
