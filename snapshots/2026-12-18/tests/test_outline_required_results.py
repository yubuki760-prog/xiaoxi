"""本章结果性节拍逐项审查：真实 run001 ch3 假阴性回归。"""
from __future__ import annotations

from core.chapter_quality_gateway import evaluate_chapter_quality
from core.outline_required_results import adjudicate_required_results


def outline():
    return {"chapters": [{
        "chapter_num": 3,
        "title": "更正一页",
        "summary": "旧案定性错误被纠正，他在卷宗销毁前完成记录更正与归档。",
        "key_scenes": [
            "林默确认从未失踪，旧案意外定性随之被推翻。",
            "林默在浸水卷宗销毁前正式入档，完成记录更正与归档。",
        ],
    }]}


def test_missing_results_block_with_actionable_rewrite():
    content = "林默填写了更正单，等待复核。"
    parsed = {"results": [
        {"outline_basis": "旧案意外定性随之被推翻", "status": "missing",
         "evidence": "仅提交更正单并等待复核"},
        {"outline_basis": "销毁前正式入档", "status": "missing",
         "evidence": "没有入档完成"},
    ]}
    result = adjudicate_required_results(parsed, content, 3, outline())
    assert result["passed"] is False
    assert len(result["missing_results"]) == 2
    assert result["score"] is None
    decision = evaluate_chapter_quality(
        {"score": 75, "passed": True, "checks": {"outline_required_results": result}},
        {}, chapter=3, task_plan={},
    )
    assert decision.passed is False
    assert decision.quality_status == "needs_review"


def test_equivalent_completion_with_locatable_quotes_passes():
    content = "旧案的意外定性被正式撤销，更正后的卷宗在销毁前完成归档。"
    parsed = {"results": [
        {"outline_basis": "旧案意外定性随之被推翻", "status": "completed",
         "quotes": ["旧案的意外定性被正式撤销"]},
        {"outline_basis": "销毁前正式入档", "status": "completed",
         "quotes": ["更正后的卷宗在销毁前完成归档"]},
    ]}
    result = adjudicate_required_results(parsed, content, 3, outline())
    assert result["passed"] is True
    assert result["missing_results"] == []
    assert result["unverified_results"] == []


def test_unsupported_missing_claim_is_unverified():
    parsed = {"results": [{"outline_basis": "旧案意外定性随之被推翻", "status": "missing"}]}
    result = adjudicate_required_results(parsed, "林默决定重新调查旧案。", 3, outline())
    assert result["passed"] is True
    assert result["unverified_results"]


def test_pending_review_quote_cannot_count_as_archived():
    content = "他把更正单放入待复核格。主任说卷宗延期一个月，等复核完再入档。"
    parsed = {"results": [
        {"outline_basis": "旧案意外定性随之被推翻", "status": "completed",
         "quotes": ["他把更正单放入待复核格"]},
        {"outline_basis": "销毁前正式入档", "status": "completed",
         "quotes": ["他把更正单放入待复核格"], "evidence": "已完成归档"},
    ]}
    result = adjudicate_required_results(parsed, content, 3, outline())
    archive = next(item for item in result["missing_results"] if "入档" in item["outline_basis"])
    assert "待复核" in archive["evidence"] or "延期" in archive["evidence"]


def test_missing_obligation_is_unverified_not_silent_pass():
    parsed = {"results": [
        {"outline_basis": "旧案意外定性随之被推翻", "status": "completed",
         "quotes": ["旧案的意外定性被正式撤销"]},
    ]}
    result = adjudicate_required_results(parsed, "旧案的意外定性被正式撤销。", 3, outline())
    assert result["passed"] is True
    assert result["obligations_assessed"] == 1
    assert result["obligations_total"] == 2
    assert any("未逐项审查" in item["reason"] for item in result["unverified_results"])


def test_task_is_registered_at_high_inspection_depth():
    from core.quality_inspector import QualityInspector

    inspector = object.__new__(QualityInspector)
    inspector.log_callback = None
    tasks = inspector._build_ai_check_tasks("正文", 3, {}, outline(), "", 3)
    assert "outline_required_results" in tasks
