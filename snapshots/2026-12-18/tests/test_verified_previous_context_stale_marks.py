"""GI-20261217-004925-2535ae 回归：stale/失效投影原文进前情通道的待核标记。"""
from __future__ import annotations

import json

# ── GI-20261217-004925-2535ae 回归：stale/失效投影原文进前情通道必须带待核标记 ──

_MARK = "【旧版本待核，不得当作已发生事实】"


def _projection_row(chapter, text, projection, status="actual_chapter_summary"):
    return {
        "chapter": chapter, "summary": text, "summary_status": status,
        "projection_status": projection, "summary_usable_as_current": False,
        "key_events": [f"第{chapter}章旧事件"],
    }


def test_stale_recent_summary_is_marked_before_all_channels():
    """最近章 stale/pending/failed/state_unavailable：原文保留 + 逐条待核标记（幂等）。"""
    from core.verified_previous_context import sanitize_progress_context
    from core.writing_context_contract import ContextBudget, select_recent_summaries

    rows = [
        _projection_row(1, "旧版本原文A主角已死亡", "stale"),
        _projection_row(2, "旧版本原文B反派被逮捕", "pending"),
        _projection_row(3, "旧版本原文C芯片已销毁", "failed"),
        _projection_row(4, "旧版本原文D结局已敲定", "state_unavailable"),
    ]
    cleaned = sanitize_progress_context({"current_chapter": 5, "previous_summaries": rows})
    kept = cleaned["previous_summaries"]
    assert [row["chapter"] for row in kept] == [1, 2, 3, 4]
    for row in kept:
        assert row["summary"].startswith(_MARK)
        assert row["summary_usable_as_current"] is False
        assert all(str(event).startswith(_MARK) for event in row["key_events"])
    serialized = json.dumps(cleaned, ensure_ascii=False)
    for fragment in ("原文A", "原文B", "原文C", "原文D", "旧事件"):
        assert fragment in serialized  # 原文保留供审计
    mechanical = "\n".join(
        f"第{s.get('chapter')}章: {s.get('summary', '')}"
        for s in select_recent_summaries(kept, 5, ContextBudget())
    )
    assert mechanical.count(_MARK) == 4
    for fragment in ("原文A", "原文B", "原文C", "原文D"):
        assert fragment in mechanical
    twice = sanitize_progress_context(cleaned)
    assert _MARK + _MARK not in json.dumps(twice, ensure_ascii=False)


def test_llm_failure_mechanical_fallback_marks_raw_stale_rows():
    """LLM 失败机械回退通道：未过 sanitize 的 stale 原文也带待核标记，不得裸露进正文。"""
    from core.writing_context_contract import ContextBudget, select_recent_summaries

    rows = [
        {"chapter": 1, "summary": "机械回退不得当作事实的旧摘要", "projection_status": "stale"},
        {"chapter": 2, "summary": "可引用的干净摘要", "summary_status": "actual_chapter_summary"},
    ]
    text = "\n".join(
        f"第{s.get('chapter')}章: {s.get('summary', '')}"
        for s in select_recent_summaries(rows, 3, ContextBudget())
    )
    assert f"{_MARK}机械回退不得当作事实的旧摘要" in text
    assert "可引用的干净摘要" in text
    assert text.count(_MARK) == 1  # 干净摘要不加标记


def test_actual_current_and_legacy_summaries_are_unaffected():
    """actual/current 与 legacy 无 state 摘要不受本修复影响。"""
    from core.verified_previous_context import sanitize_progress_context

    rows = [
        {"chapter": 1, "summary": "现行事实摘要甲", "summary_status": "actual_chapter_summary"},
        {
            "chapter": 2, "summary": "现行事实摘要乙", "summary_status": "actual_chapter_summary",
            "projection_status": "current", "summary_usable_as_current": True,
        },
    ]
    cleaned = sanitize_progress_context({"current_chapter": 3, "previous_summaries": rows})
    assert [row["summary"] for row in cleaned["previous_summaries"]] == [
        "现行事实摘要甲", "现行事实摘要乙",
    ]


def test_archived_blocks_stale_marked_and_legacy_without_state_kept():
    """归档 stale 块原文带待核标记保留；legacy 无 state 块不误报、原样保留。"""
    from core.verified_previous_context import sanitize_archived_summaries

    blocks = [
        {"chapters": "1-10", "compressed_summary": "归档旧章纲要legacy兼容保留"},
        {
            "chapters": "11-20", "compressed_summary": "旧版本归档原文不得进中期通道",
            "projection_status": "stale", "summary_usable_as_current": False,
        },
        {
            "chapters": "21-30", "compressed_summary": "hash失配归档原文",
            "projection_status": "state_unavailable", "summary_usable_as_current": False,
        },
    ]
    cleaned = sanitize_archived_summaries(blocks)
    assert [block["chapters"] for block in cleaned] == ["1-10", "11-20", "21-30"]
    assert cleaned[0]["compressed_summary"] == "归档旧章纲要legacy兼容保留"
    assert cleaned[1]["compressed_summary"] == _MARK + "旧版本归档原文不得进中期通道"
    assert cleaned[2]["compressed_summary"] == _MARK + "hash失配归档原文"
    assert cleaned[2].get("summary_usable_as_current") is False


def test_unverifiable_archive_range_is_treated_as_untrusted():
    """归档区间无法枚举时按不可验证处理：原文带待核标记保留。"""
    from core.verified_previous_context import sanitize_archived_summaries

    cleaned = sanitize_archived_summaries(
        [{"chapters": "1-999999", "compressed_summary": "区间不可枚举的归档原文"}],
        project_dir="X",
    )
    assert cleaned
    assert cleaned[0]["compressed_summary"] == _MARK + "区间不可枚举的归档原文"
    assert cleaned[0].get("summary_usable_as_current") is False
