"""连续性 finding 的多条 evidence 也必须带正文 hash 与可定位偏移。"""
from __future__ import annotations

from core.audit_finding_evidence import attach_finding_evidence


def _chapters():
    return [{
        "number": 8,
        "content": "周启明说：你都被停赛了。林越把名单放回桌上。",
        "content_hash": "hash8", "source_file": "ch8.md",
    }]


def test_evidence_list_gets_source_hash_and_offsets():
    finding = {
        "chapter": 8, "type": "character_name_drift_candidate",
        "issue": "近形姓名", "severity": "warning",
        "evidence": [{"chapter": 8, "line": 3, "quote": "你都被停赛了"}],
    }
    result = attach_finding_evidence(finding, _chapters())
    evidence = result["evidence"][0]
    assert evidence["source_hash"] == "hash8"
    assert evidence["source_file"] == "ch8.md"
    assert evidence["char_start"] >= 0
    assert evidence["char_end"] > evidence["char_start"]
    assert evidence["line_start"] >= 1
    assert result["evidence_locatable"] is True
    assert result["unlocatable_evidence"] is False


def test_any_missing_quote_marks_finding_unlocatable_review():
    finding = {
        "chapter": 8, "type": "character_name_drift_candidate", "severity": "warning",
        "evidence": [
            {"chapter": 8, "quote": "你都被停赛了"},
            {"chapter": 8, "quote": "当前正文不存在的句子"},
        ],
    }
    result = attach_finding_evidence(finding, _chapters())
    assert result["evidence_locatable"] is False
    assert result["unlocatable_evidence"] is True
    assert result["contradiction_confirmed"] is False
    assert result["severity"] == "review"
    assert result["evidence"][1]["unlocatable_evidence"] is True


def test_ellipsis_evidence_uses_v2_rule_and_keeps_segment_metadata():
    content = "林越核对第一组曲线。中间还有一段无关内容。他最终记住了关键结论。"
    chapters = [{"number": 8, "content": content, "content_hash": "hash8"}]
    finding = {
        "chapter": 8,
        "evidence": [{"chapter": 8, "quote": "林越核对第一组曲线……他最终记住了关键结论"}],
    }
    result = attach_finding_evidence(finding, chapters)
    evidence = result["evidence"][0]
    assert result["evidence_locatable"] is True
    assert evidence["evidence_match_kind"] == "ellipsis_segments"
    assert result["evidence_rule_version"] == "audit-evidence-locator-v2"


def test_invalid_chapter_in_one_evidence_row_does_not_abort_report():
    finding = {"chapter": 8, "evidence": [{"chapter": "bad", "quote": "任何引文"}]}
    result = attach_finding_evidence(finding, _chapters())
    assert result["evidence_locatable"] is False
    assert result["evidence"][0]["unlocatable_evidence"] is True
    assert result["severity"] == "review"


def test_invalid_top_level_chapter_with_quote_degrades_without_aborting():
    finding = {"chapter": "bad", "quote": "任何可定位引文", "severity": "warning"}
    result = attach_finding_evidence(finding, _chapters())
    assert result["evidence_locatable"] is False
    assert result["unlocatable_evidence"] is True
    assert result["contradiction_confirmed"] is False
    assert result["severity"] == "review"
    assert "source_hash" not in result


def test_audit_result_with_bad_top_level_chapter_finishes_and_keeps_finding():
    from core.audit_finding_evidence import attach_audit_result_evidence
    from core.book_final_audit import AuditResult

    result = AuditResult()
    result.checks["timeline"] = {
        "findings": [{"chapter": "bad", "quote": "任何可定位引文", "severity": "warning"}],
    }
    result.findings = [dict(result.checks["timeline"]["findings"][0])]
    attach_audit_result_evidence(result, _chapters())
    for finding in (result.checks["timeline"]["findings"][0], result.findings[0]):
        assert finding["unlocatable_evidence"] is True
        assert finding["severity"] == "review"


def test_forgotten_plotline_uses_planted_chapter_quote_without_confirming_plothole():
    content = "孟广白说：我总觉得这事不止一个卡组的问题。\n\n后来他们离开走廊。"
    chapters = [{
        "number": 3, "content": content, "content_hash": "hash3", "source_file": "ch3.md",
    }]
    finding = {
        "chapter": 19, "planted_chapter": 3, "type": "forgotten_plotline",
        "description": "伏笔「这事不止一个卡组的问题」已16章未回收",
        "severity": "warning",
    }
    result = attach_finding_evidence(finding, chapters)
    assert result["evidence_locatable"] is True
    assert result["source_hash"] == "hash3"
    assert result["chapter"] == 19
    assert result["evidence_chapter"] == 3
    assert result["contradiction_confirmed"] is False
    assert result["review_reason"] == "planted_hint_only_not_confirmed_unresolved"


def test_finding_without_quote_or_evidence_is_not_fabricated():
    finding = {"chapter": 12, "type": "time_reversal_without_transition", "issue": "时间倒流"}
    result = attach_finding_evidence(finding, _chapters())
    assert "source_hash" not in result
    assert "unlocatable_evidence" not in result
