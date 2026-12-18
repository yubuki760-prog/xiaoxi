"""后续章事件边界必须能从真实工程 machine_outline.json 读取。"""
from __future__ import annotations

import json

from core.arc_outline_context import render_next_chapter_boundary


def test_next_chapter_boundary_reads_machine_outline(tmp_path):
    outline_dir = tmp_path / "01_大纲"
    outline_dir.mkdir()
    (outline_dir / "machine_outline.json").write_text(json.dumps({
        "chapters": [
            {"chapter_num": 1, "title": "第一章", "summary": "发现异常"},
            {"chapter_num": 2, "title": "第二章", "summary": "调出登记簿",
             "key_scenes": ["发现流水号冲突", "用装订线孔证据迫使承认"]},
        ],
    }), encoding="utf-8")

    block = render_next_chapter_boundary({"project_dir": str(tmp_path)}, 1)

    assert "第2章《第二章》" in block
    assert "调出登记簿" in block
    assert "流水号冲突" in block
    assert "不得提前完成" in block


def test_missing_outline_returns_empty_not_fabricated(tmp_path):
    assert render_next_chapter_boundary({"project_dir": str(tmp_path)}, 1) == ""


def test_next_chapter_flight_requires_custody_precondition_guard():
    plan = {"chapter_context": {"chapter_outline": [
        {"chapter_num": 3, "title": "非法持有", "summary": "被定性为嫌疑人"},
        {"chapter_num": 4, "title": "雨巷潜行",
         "summary": "她拖着疲惫身躯在暴雨中穿梭于废弃巷道，逃离追捕并寻找目击者",
         "key_scenes": ["依据建筑图纸推演路线", "潜行至废弃街区"]},
    ]}}

    block = render_next_chapter_boundary(plan, 3)

    assert "行动前提" in block
    assert "不得在本章末尾无后续安排地写成已被正式羁押、押上警车或彻底切断自由行动" in block


def test_rewrite_feedback_keeps_next_chapter_custody_guard():
    from core.chapter_rewrite_guide_feedback import compose_rewrite_feedback

    plan = {"chapter_num": 3, "chapter_context": {"chapter_outline": [
        {"chapter_num": 4, "title": "雨巷潜行",
         "summary": "她在暴雨巷道中逃离追捕并寻找目击者"},
    ]}}
    feedback = compose_rewrite_feedback(
        "调查员指控证据不足", {"issues": ["主角未主动核验"], "_task_plan": plan}, "旧稿正文",
    )

    assert "【行动前提】" in feedback
    assert "不得在本章末尾无后续安排地写成已被正式羁押" in feedback


def test_rewrite_feedback_reads_nested_real_task_plan():
    from core.chapter_rewrite_guide_feedback import compose_rewrite_feedback

    plan = {"project_dir": "missing", "chapter_context": {"chapter_outline": [
        {"chapter_num": 4, "title": "雨巷潜行", "summary": "她逃离追捕，在巷道中潜行"},
    ]}}
    feedback = compose_rewrite_feedback("修正问题", {
        "chapter": 3, "issues": ["情感转折突兀"],
        "ai_analysis": {"_task_plan": plan},
    }, "旧稿正文")

    assert "【行动前提】" in feedback


def test_stationary_next_chapter_does_not_add_flight_guard():
    plan = {"chapter_context": {"chapter_outline": [
        {"chapter_num": 3, "title": "非法持有", "summary": "被定性为嫌疑人"},
        {"chapter_num": 4, "title": "审讯室", "summary": "她在审讯中核对编号与授权记录"},
    ]}}

    block = render_next_chapter_boundary(plan, 3)

    assert "行动前提" not in block
