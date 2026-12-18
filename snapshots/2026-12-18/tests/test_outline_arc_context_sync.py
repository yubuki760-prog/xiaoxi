"""章纲对账结果同步到弧上下文与渲染缓存。"""

from __future__ import annotations


def test_arc_prompt_consumer_refreshes_stale_context_copy_from_override():
    import json

    from core.plot_arc_generator import PlotArcGenerator

    old_summary = "门外出现便衣调查员并定性为嫌疑人"
    rows = [{"chapter_num": 3, "summary": old_summary}]
    world = '"chapter_outline": ' + json.dumps(rows, ensure_ascii=False)
    revised = {"chapter_num": 3, "summary": "【本章新进展】核对编号"}
    plan = {
        "chapter_num": 3,
        "chapter_context": {"chapter_outline": rows, "world_setting": world},
        "_reconciled_chapter_outlines": {3: revised},
    }
    generator = object.__new__(PlotArcGenerator)
    parts = []
    generator._bc_chapter_context(parts, plan)
    prompt = "\n".join(parts)
    assert old_summary not in prompt
    assert "核对编号" in prompt


def test_arc_sync_preserves_real_list_outline_and_refreshes_rendered_cache():
    import json

    from core.outline_reconciliation_service import sync_reconciled_chapter_context

    old_summary = "门外出现便衣调查员"
    rows = [
        {"chapter_num": 3, "summary": old_summary},
        {"chapter_num": 4, "summary": "雨巷潜行"},
    ]
    world = '"chapter_outline": ' + json.dumps(rows, ensure_ascii=False)
    plan = {"chapter_context": {"chapter_outline": rows, "world_setting": world}}
    revised = {"chapter_num": 3, "summary": "【本章新进展】核对编号"}
    audit = {"status": "reconciled", "remaining_items": ["核对编号并发现时间矛盾"]}
    sync_reconciled_chapter_context(plan, {"chapter_outline": revised}, 3, audit)
    context = plan["chapter_context"]
    assert isinstance(context["chapter_outline"], list)
    current = next(row for row in context["chapter_outline"] if row["chapter_num"] == 3)
    assert current["key_scenes"] == ["核对编号并发现时间矛盾"]
    assert old_summary not in context["world_setting"]
    assert "雨巷潜行" in context["world_setting"]
