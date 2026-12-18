"""TR-10.2：终审引文必须可定位；找不到原文时降级，不得冒充确定矛盾。"""
from __future__ import annotations

from core.audit_evidence_locator import attach_locatable_evidence


def _chapters():
    return [
        {"number": 1, "content": "三月二日清晨，林越在训练馆核对录像。", "content_hash": "h1"},
        {"number": 2, "content": "四月二日深夜，他终于拿到完整版本记录。", "content_hash": "h2"},
    ]


def _locate_date(chapter, quote):
    return attach_locatable_evidence(
        {"chapter": chapter, "quote": quote, "issue": "日期"},
        _chapters(), default_chapter=chapter,
    )


def test_real_date_quotes_are_located_with_source_hash_and_offsets():
    first = _locate_date(1, "三月二日清晨")
    second = _locate_date(2, "四月二日深夜")
    fields = (
        "evidence_locatable", "unlocatable_evidence", "source_hash",
        "char_start", "char_end", "line_start",
    )
    assert {key: first[key] for key in fields} == {
        "evidence_locatable": True, "unlocatable_evidence": False,
        "source_hash": "h1", "char_start": 0,
        "char_end": len("三月二日清晨"), "line_start": 1,
    }
    assert second["evidence_locatable"] is True
    assert second["source_hash"] == "h2"
    assert first["normalized_char_start"] >= 0
    assert "contradiction_confirmed" not in first


def test_missing_quote_becomes_unlocatable_review_not_confirmed_contradiction():
    item = attach_locatable_evidence(
        {"chapter": 2, "quote": "三月二日上午根本不存在的句子", "issue": "日期冲突",
         "severity": "warning"},
        _chapters(), default_chapter=2,
    )
    assert item["unlocatable_evidence"] is True
    assert item["evidence_locatable"] is False
    assert item["contradiction_confirmed"] is False
    assert item["severity"] == "review"
    assert "无法在当前正文定位" in item["issue"]
    assert item["source_hash"] == "h2"


def test_inference_without_quote_does_not_invent_location():
    original = {"chapter": 2, "description": "时间可能倒流"}
    item = attach_locatable_evidence(dict(original), _chapters(), default_chapter=2)
    assert item == original


def test_ellipsis_quote_locates_separate_passages_without_claiming_continuous_text():
    content = "林越在训练馆核对三份曲线。\n\n对方要求内部核实数据。\n\n他最终记住了关键线索。"
    chapters = [{"number": 1, "content": content, "content_hash": "h1"}]
    quote = "林越在训练馆核对三份曲线……他最终记住了关键线索。"

    item = attach_locatable_evidence(
        {"chapter": 1, "quote": quote, "issue": "证据"}, chapters, default_chapter=1,
    )

    assert item["evidence_locatable"] is True
    assert item["evidence_match_kind"] == "ellipsis_segments"
    assert item["evidence_segment_count"] == 2
    assert item["char_start"] == 0
    assert item["char_end"] == len(content)
    assert item["normalized_char_start"] == 0


def test_short_or_missing_ellipsis_segment_is_not_locatable():
    chapters = [{"number": 1, "content": "这是足够长的第一段正文，用来测试定位。", "content_hash": "h1"}]
    missing = attach_locatable_evidence(
        {"chapter": 1, "quote": "这是足够长的第一段正文……不存在的第二段正文"},
        chapters, default_chapter=1,
    )
    short = attach_locatable_evidence(
        {"chapter": 1, "quote": "这是足够长的第一段正文……他"},
        chapters, default_chapter=1,
    )
    assert missing["evidence_locatable"] is False
    assert short["evidence_locatable"] is False


def test_coherence_comparison_wires_current_chapter_content_to_locator():
    from core.book_final_audit import _CoherenceDimensionAudit

    audit = _CoherenceDimensionAudit(_chapters(), engine=None)
    fingerprints = [type("FP", (), {"chapter_num": number})() for number in (1, 2)]

    def method(_current, _previous, _all_previous):
        return 80.0, [{
            "type": "time_reversal", "description": "时间倒流",
            "quote": "当前正文没有这句告警引文",
        }], []

    findings, _scores, _comparisons = audit._compare_fingerprints(
        "timeline", method, fingerprints,
    )
    assert len(findings) == 1
    assert findings[0]["unlocatable_evidence"] is True
    assert findings[0]["chapter"] == 2
