"""P334: malformed persisted setting cards must not abort chapter auditing."""

from __future__ import annotations

from core.setting_consistency_auditor import SettingConsistencyAuditor


def _auditor():
    return SettingConsistencyAuditor()


def test_non_mapping_cards_are_skipped():
    auditor = _auditor()
    cards = [None, "bad", 7, {"name": "沈舟", "category": "角色"}]

    entities = auditor._extract_known_entities(cards)

    assert entities.get("沈舟") == "角色"


def test_non_string_card_name_and_features_are_normalized():
    auditor = _auditor()

    entities = auditor._extract_known_entities([
        {"name": None, "category": "角色", "features": None},
        {"name": 123, "category": "角色", "features": ["沉稳", None, 9]},
    ])

    assert "123" not in entities
    assert entities.get("沉稳") == "角色"


def test_attribute_check_skips_bad_cards_and_non_string_summary():
    auditor = _auditor()
    cards = [
        None,
        "bad",
        {"category": "角色", "name": "沈舟", "summary": None, "features": ["沉稳"]},
        {"category": "角色", "name": 123, "summary": "冷静", "features": None},
    ]

    issues = auditor._check_attribute_consistency("沈舟慌乱地退了一步。", cards)

    assert len(issues) == 1
    assert issues[0].entity_name == "沈舟"


def test_audit_chapter_bad_payload_does_not_crash():
    auditor = _auditor()

    empty = auditor.audit_chapter(None, None)
    assert empty.issue_count == 0

    result = auditor.audit_chapter(
        "沈舟慌乱地退了一步。",
        [None, {"category": "角色", "name": "沈舟", "features": ["沉稳"]}],
        chapter_num=3,
    )

    assert result.chapter_num == 3
    assert result.issue_count >= 1
    assert 0.0 <= result.consistency_score <= 1.0


def test_empty_text_with_cards_returns_no_false_conflicts():
    result = _auditor().audit_chapter("", [{"name": "沈舟"}])
    assert result.issues == []
    assert result.consistency_score == 1.0


def test_amount_candidates_skip_bad_units_and_chapters():
    from core.setting_consistency_auditor import amount_revision_candidates

    units = [
        None,
        "bad",
        {"chapter": "x", "line": 1, "quote": "赔偿金额改成八万"},
        {"chapter": 1, "line": "bad", "quote": "赔偿金额改成八万"},
        {"chapter": 1, "line": 2, "quote": None},
    ]

    assert amount_revision_candidates(units) == []
    assert amount_revision_candidates(None) == []
