"""Task23：多源终审告警合并为可追溯、可裁决、hash 敏感的复核队列。"""
from __future__ import annotations

import json

from core.audit_review_queue import (
    build_review_queue, findings_from_audit_payload, record_verdict,
)


def _finding(source, chapter, quote="沈砚秋站在门口。", **extra):
    return {
        "source": source, "check": "scene_continuity", "chapter": chapter,
        "severity": "high", "message": "场景承接断裂", "quote": quote,
        "source_file": f"system/final_audit/{source}.json",
        "content_hash": extra.pop("content_hash", "hash-current"),
        "source_hash": "report-file-hash", **extra,
    }


def test_multiple_sources_merge_only_same_finding_and_keep_all_provenance(tmp_path):
    queue = build_review_queue(tmp_path, [
        _finding("book_final", 2),
        _finding("long_form", 2),
        _finding("adjacent", 2, previous_quote="刑警仍在屋内。", current_quote="她独自拆开芯片。"),
    ], accepted_hashes={2: "hash-current"})
    assert len(queue["items"]) == 1
    item = queue["items"][0]
    assert {row["source"] for row in item["sources"]} == {"book_final", "long_form", "adjacent"}
    assert item["status"] == "pending"
    assert item["chapter"] == 2
    assert any(row.get("previous_quote") for row in item["evidence"])


def test_stale_source_hash_is_not_presented_as_current_accepted_issue(tmp_path):
    queue = build_review_queue(tmp_path, [_finding("old", 2, source_hash="old-hash")],
                               accepted_hashes={2: "new-hash"})
    item = queue["items"][0]
    assert item["freshness"] == "stale"
    assert item["status"] == "stale"
    assert item["accepted_hash"] == "new-hash"


def test_verdict_is_persisted_and_repeat_build_keeps_decision(tmp_path):
    findings = [_finding("book_final", 2)]
    first = build_review_queue(tmp_path, findings, accepted_hashes={2: "hash-current"})
    issue_id = first["items"][0]["issue_id"]
    saved = record_verdict(
        tmp_path, issue_id, verdict="false_positive", reviewer="test",
        reason="前文已交代离开", evidence="第2章第1段",
    )
    assert saved["verdict"] == "false_positive"
    second = build_review_queue(tmp_path, findings, accepted_hashes={2: "hash-current"})
    assert second["items"][0]["status"] == "false_positive"
    path = tmp_path / "system" / "final_audit" / "review_decisions.json"
    assert json.loads(path.read_text(encoding="utf-8"))["decisions"]


def test_new_accepted_hash_does_not_reuse_old_false_positive_verdict(tmp_path):
    findings = [_finding("book_final", 2)]
    first = build_review_queue(tmp_path, findings, accepted_hashes={2: "hash-current"})
    issue_id = first["items"][0]["issue_id"]
    record_verdict(tmp_path, issue_id, verdict="false_positive", reviewer="test", reason="已有转场")
    changed = build_review_queue(
        tmp_path, [_finding("book_final", 2, content_hash="hash-new")],
        accepted_hashes={2: "hash-new"},
    )
    assert changed["items"][0]["issue_id"] != issue_id
    assert changed["items"][0]["status"] == "pending"


def test_issue_message_and_source_hash_are_used_for_real_audit_freshness(tmp_path):
    queue = build_review_queue(tmp_path, [{
        "source": "FirstParagraphHookDetector", "chapter": 2,
        "issue": "章首钩子启发式评分 50/100", "quote": "雨声远去。",
        "source_hash": "old-accepted-body-hash",
    }], accepted_hashes={2: "new-accepted-body-hash"})
    item = queue["items"][0]
    assert item["message"] == "章首钩子启发式评分 50/100"
    assert item["freshness"] == "stale"
    assert item["status"] == "stale"


def test_same_top_level_and_check_finding_is_not_counted_twice():
    finding = {
        "chapter": 2, "issue": "章首钩子评分 50", "quote": "雨声远去。",
        "source": "FirstParagraphHookDetector", "source_hash": "hash-current",
    }
    payload = {
        "checks": {"chapter_endings": {"status": "executed", "findings": [finding]}},
        "findings": [finding],
    }
    findings, _coverage = findings_from_audit_payload(payload)
    assert len(findings) == 1
    assert findings[0]["check"] == "chapter_endings"
    assert findings[0]["source"] == "FirstParagraphHookDetector"


def test_same_hook_from_summary_and_check_merges_but_different_messages_stay_separate(tmp_path):
    base = {
        "chapter": 2, "issue": "章首钩子启发式评分 50/100",
        "quote": "雨声远去。", "source_hash": "hash-current",
    }
    queue = build_review_queue(tmp_path, [
        {**base, "check": "chapter_endings", "source": "book_final_audit:chapter_endings"},
        {**base, "check": "audit", "source": "FirstParagraphHookDetector.detect"},
        {**base, "check": "chapter_endings", "issue": "章首钩子启发式评分 40/100"},
    ], accepted_hashes={2: "hash-current"})
    assert len(queue["items"]) == 2
    merged = next(row for row in queue["items"] if "50/100" in row["message"])
    assert len(merged["sources"]) == 2
    assert len({row["issue_id"] for row in queue["items"]}) == 2


def test_evidence_locator_suffix_does_not_duplicate_same_audit_finding(tmp_path):
    raw = {
        "chapter": 1, "check": "chapter_endings",
        "issue": "章首钩子启发式评分 55/100", "quote": "旧版本首句",
        "source_hash": "hash-current",
    }
    located = {
        **raw,
        "issue": raw["issue"] + "（引文无法在当前正文定位，降级为证据待核，不作为确定矛盾）",
        "unlocatable_evidence": True,
    }
    findings, _ = findings_from_audit_payload({
        "checks": {"chapter_endings": {"findings": [located]}},
        "findings": [raw],
    })
    assert len(findings) == 1
    queue = build_review_queue(tmp_path, findings, accepted_hashes={1: "hash-current"})
    assert len(queue["items"]) == 1


def test_planted_hint_hash_is_compared_with_planted_chapter_not_report_chapter(tmp_path):
    finding = {
        "chapter": 19, "planted_chapter": 3, "evidence_chapter": 3,
        "type": "forgotten_plotline", "issue": "伏笔「旧匿名短信」已16章未回收",
        "quote": "旧匿名短信", "source_hash": "hash3",
        "requires_review": True, "contradiction_confirmed": False,
    }
    queue = build_review_queue(
        tmp_path, [finding], accepted_hashes={3: "hash3", 19: "hash19"},
    )
    item = queue["items"][0]
    assert item["freshness"] == "current"
    assert item["status"] == "needs_review"
    assert item["accepted_hash"] == "hash3"


def test_unverified_and_skipped_audit_checks_remain_visible(tmp_path):
    queue = build_review_queue(
        tmp_path, [], accepted_hashes={},
        coverage=[{"check": "semantic", "status": "skipped", "reason": "llm_unavailable"}],
    )
    assert queue["coverage"][0]["status"] == "skipped"
    assert queue["summary"]["open"] == 0
    assert queue["summary"]["unverified"] == 1
