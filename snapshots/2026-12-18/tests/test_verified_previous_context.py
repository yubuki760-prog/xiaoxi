"""上章事实摘要的唯一可信来源与 accepted 末尾降级。"""
from __future__ import annotations

import hashlib
import json

from core.verified_previous_context import verified_previous_block


def _project(tmp_path, summary, status=""):
    directory = tmp_path / "02_章节" / "第001章"
    directory.mkdir(parents=True)
    opening = "开头是雨声和旧工作台。" * 10
    ending = "刑警仍举着枪，沈砚秋寻找脱身机会。"
    body = opening + "\n\n" + ending
    (directory / "正文.md").write_text(body, encoding="utf-8")
    record = {
        "content_hash": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "summary": summary,
    }
    if status:
        record["summary_status"] = status
    (directory / "chapter_001.json").write_text(
        json.dumps(record, ensure_ascii=False), encoding="utf-8",
    )
    return body


def test_outline_or_unknown_summary_cannot_be_verified_fact(tmp_path):
    body = _project(tmp_path, "本章警方封锁现场并逮捕主角。", "unverified_source")
    block = verified_previous_block(
        {"last_chapter_ending": body[-800:]}, project_dir=str(tmp_path), previous=1,
    )
    assert "已核对 hash 的实际摘要" not in block
    assert "警方封锁现场并逮捕主角" not in block
    assert "刑警仍举着枪" in block


def test_legacy_summary_without_provenance_is_not_fact(tmp_path):
    _project(tmp_path, "旧记录中的章纲计划。")
    block = verified_previous_block(
        {"last_chapter_ending": "刑警仍举着枪。"},
        project_dir=str(tmp_path), previous=1,
    )
    assert "旧记录中的章纲计划" not in block
    assert "摘要来源待核" in block or "上章末尾短线索" in block


def test_legacy_progress_outline_summary_is_not_injected_as_fact():
    from core.chapter_generator import ChapterGenerator
    from tests.test_chapter_prompt_weight_reduction import _prompt_generator

    generator = _prompt_generator()
    generator._format_context_summary = ChapterGenerator._format_context_summary.__get__(generator)
    context = {"previous_summaries": [{
        "chapter": 1, "summary": "章纲计划：警方逮捕主角并烧毁芯片。",
    }]}
    prompt = generator._build_chapter_prompt(
        2, {"genre": "悬疑", "project_dir": ""}, context, None, {"summary": "继续"},
    )
    assert "警方逮捕主角并烧毁芯片" not in prompt
    assert "摘要待重建" in prompt


def test_progress_context_drops_current_candidate_and_unverified_summary_facts():
    from core.verified_previous_context import sanitize_progress_context

    rows = [
        {"chapter": 2, "summary": "已接受前章事实", "summary_status": "actual_chapter_summary"},
        {
            "chapter": 3, "summary": "当前章撞门并认定嫌疑人",
            "summary_status": "unverified_source", "projection_status": "current",
            "summary_usable_as_current": True, "key_events": ["当前章候选事件"],
        },
        {
            "chapter": 4, "summary": "未来章计划", "summary_status": "actual_chapter_summary",
        },
    ]
    cleaned = sanitize_progress_context({"current_chapter": 3, "previous_summaries": rows})
    assert [row["chapter"] for row in cleaned["previous_summaries"]] == [2]

    previous = sanitize_progress_context({
        "current_chapter": 4,
        "previous_summaries": [
            {
                "chapter": 2, "summary": "未核实旧摘要", "summary_status": "unverified_source",
                "projection_status": "current", "summary_usable_as_current": True,
                "key_events": ["未核实事件"],
            },
            {"chapter": 3, "summary": "已接受前章", "summary_status": "actual_chapter_summary"},
            {
                "chapter": 1, "summary": "旧hash摘要正文不得当最新事实",
                "summary_status": "actual_chapter_summary", "projection_status": "stale",
                "summary_usable_as_current": False,
            },
        ],
    })
    serialized = json.dumps(previous, ensure_ascii=False)
    assert "未核实旧摘要" not in serialized
    assert "未核实事件" not in serialized
    assert "已接受前章" in serialized


def test_context_rebuild_drops_stale_cached_milestone_block_only_when_requested():
    from core.verified_previous_context import sanitize_progress_context

    context = {
        "current_chapter": 3,
        "previous_context": "已核对的上章结尾\n\n【里程碑锚点 — 长线记忆融合】\n📍 ch3 旧纲",
        "previous_summaries": [],
    }
    rebuilt = sanitize_progress_context(context, refresh_milestones=True)
    assert "已核对的上章结尾" in rebuilt["previous_context"]
    assert "ch3 旧纲" not in rebuilt["previous_context"]
    displayed = sanitize_progress_context(context)
    assert "ch3 旧纲" in displayed["previous_context"]


def test_explicit_actual_summary_is_used(tmp_path):
    _project(tmp_path, "沈砚秋拒绝交出芯片并从通风管逃离。", "actual_chapter_summary")
    block = verified_previous_block(
        {"last_chapter_ending": "刑警仍举着枪。"},
        project_dir=str(tmp_path), previous=1,
    )
    assert "已核对 hash 的实际摘要" in block
    assert "拒绝交出芯片" in block
