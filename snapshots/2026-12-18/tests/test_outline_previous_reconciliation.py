"""前章事实—本章章纲核销的证据契约测试。"""
from __future__ import annotations


def test_locatable_previous_event_is_moved_to_consequence_focus():
    from core.outline_previous_reconciliation import reconcile_outline_with_previous

    previous = "门被猛地撞开了。手电筒的光柱刺破昏暗，调查员进入室内并控制住门口。"
    outline = {"title": "非法持有", "summary": "门外出现调查员并破门，主角被指控。",
               "key_scenes": ["调查员破门"]}
    decision = {
        "already_happened": [{
            "item": "调查员破门进入",
            "previous_quote": "门被猛地撞开了。手电筒的光柱刺破昏暗",
        }],
        "remaining_focus": "调查员当场封存试剂并核对编号；主角必须从记录矛盾中找到反证。",
    }
    result = reconcile_outline_with_previous(outline, previous, decision)
    assert result["status"] == "reconciled"
    assert "只写后果" in result["outline"]["summary"]
    assert "核对编号" in result["outline"]["summary"]
    assert result["outline"]["_previous_outline_summary"] == outline["summary"]
    assert result["covered"][0]["item"] == "调查员破门进入"


def test_unlocatable_quote_never_rewrites_outline():
    from core.outline_previous_reconciliation import reconcile_outline_with_previous

    outline = {"summary": "主角第一次发现加密档案"}
    decision = {
        "already_happened": [{
            "item": "主角发现加密档案", "previous_quote": "前章根本没有这段文字",
        }],
        "remaining_focus": "她继续核对档案来源并发现新的时间矛盾。",
    }
    result = reconcile_outline_with_previous(outline, "前文只有雨声。", decision)
    assert result["status"] == "unchanged"
    assert result["outline"] is outline
    assert result["covered"] == []
    assert result["rejected"][0]["reason"] == "quote_not_locatable"


def test_prefix_only_quote_is_not_enough_to_cover_event():
    from core.outline_previous_reconciliation import reconcile_outline_with_previous

    outline = {"summary": "首次破解档案"}
    decision = {
        "already_happened": [{"item": "破解档案", "previous_quote": "门被猛地撞开了，随后发生了许多并未写出的事情，包括破解档案"}],
        "remaining_focus": "她继续核对档案来源并发现新的时间矛盾。",
    }
    result = reconcile_outline_with_previous(outline, "门被猛地撞开了。", decision)
    assert result["status"] == "unchanged"
    assert result["covered"] == []


def test_abstract_legal_status_is_not_reconciled_by_merely_locatable_quote():
    from core.outline_previous_reconciliation import reconcile_outline_with_previous

    previous = "她担心被认定为非法持有，却没有听到任何正式指控。"
    outline = {"summary": "调查员定性其为非法持有嫌疑人"}
    decision = {
        "already_happened": [{"item": "定性其为非法持有违禁试剂的嫌疑人", "previous_quote": previous}],
        "remaining_focus": "调查员正式核对编号并宣布控制措施，主角发现记录矛盾。",
        "remaining_items": ["正式指控与编号核对"],
    }
    result = reconcile_outline_with_previous(outline, previous, decision)
    assert result["status"] == "unchanged"
    assert result["rejected"][0]["reason"] == "abstract_result_not_auto_reconciled"


def test_reconciled_chapter_replaces_raw_row_rendered_in_prompt():
    from core.arc_outline_context import render_arc_chapter_outline
    from core.outline_reconciliation_service import apply_reconciliation_to_arc

    raw = {"chapter_num": 3, "title": "非法持有", "summary": "门外出现调查员",
           "key_scenes": ["门缝下渗入的手电筒光柱"]}
    reconciled = {"chapter_num": 3, "title": "非法持有",
                  "summary": "【前章已发生】门已被撞开。【本章新进展】正式定性并核对编号",
                  "key_scenes": ["面临被定性的风险"]}
    arc = {"summary": "旧方向", "chapters": [raw]}
    context = {"chapter_outline": reconciled}
    audit = {"status": "reconciled", "remaining_items": ["正式定性并核对编号"]}

    revised = apply_reconciliation_to_arc(arc, context, audit, single_chapter=True)
    rendered = render_arc_chapter_outline(revised)

    assert "【本章新进展】正式定性并核对编号" in rendered
    assert "1. 正式定性并核对编号" in rendered
    assert "门外出现调查员" not in rendered
    assert "门缝下渗入的手电筒光柱" not in rendered


def test_volume_loader_applies_reconciled_override_for_semantic_context(tmp_path):
    import json
    import types

    from core.context_builder import ContextBuilder

    outline_dir = tmp_path / "01_大纲"
    outline_dir.mkdir()
    rows = [
        {"chapter_num": 2, "summary": "上一章"},
        {"chapter_num": 3, "summary": "旧：门外出现调查员"},
        {"chapter_num": 4, "summary": "下一章"},
    ]
    (outline_dir / "volume_01_outline.json").write_text(
        json.dumps(rows, ensure_ascii=False), encoding="utf-8",
    )
    reconciled = {"chapter_num": 3, "summary": "【本章新进展】正式定性并核对编号",
                  "key_scenes": ["正式定性并核对编号"]}
    host = types.SimpleNamespace(task_plan={
        "_reconciled_chapter_outlines": {"3": reconciled},
    })

    loaded, _ = ContextBuilder._load_current_volume_outline(host, str(tmp_path), 3)
    by_number = {row["chapter_num"]: row for row in loaded}
    assert by_number[3]["summary"] == reconciled["summary"]
    assert by_number[2]["summary"] == "上一章"
    assert by_number[4]["summary"] == "下一章"


def test_missing_remaining_focus_blocks_partial_rewrite():
    from core.outline_previous_reconciliation import reconcile_outline_with_previous

    previous = "门被猛地撞开了。"
    outline = {"summary": "破门"}
    decision = {"already_happened": [{"item": "破门", "previous_quote": "门被猛地撞开了。"}],
                "remaining_focus": "继续"}
    result = reconcile_outline_with_previous(outline, previous, decision)
    assert result["status"] == "unresolved"
    assert result["outline"] is outline
