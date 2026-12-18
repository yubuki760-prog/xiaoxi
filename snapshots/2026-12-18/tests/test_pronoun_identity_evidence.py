"""真实 run013 代词误判：别名、引号差异与男性委托人指代归属。"""
from __future__ import annotations


def test_real_run013_world_and_accented_cliche_aliases_restore_coverage():
    from core.quality_dimension_aliases import canonicalize_dimension_scores

    canonical, aliases = canonicalize_dimension_scores({
        "world_view_consistency": {"score": 85},
        "anti_cliché_and_ai_flavor": {"score": 78},
    })
    assert canonical["worldbuilding_and_lore"]["score"] == 85
    assert canonical["anti_cliche_execution"]["score"] == 78
    assert aliases["world_view_consistency"] == "worldbuilding_and_lore"


def test_ascii_and_chinese_quote_variants_do_not_fabricate_missing_evidence():
    from core.quality_evidence_guard import evidence_missing

    parsed = {
        "_evidence_check_enabled": True,
        "_chapter_content": "沈砚秋说：“这不是自然损坏。”她伸出手。",
        "_task_plan": {"main_character": "沈砚秋", "main_character_pronoun": "她"},
    }
    record = {
        "rule_id": "pronoun_schizophrenia", "issue": "代词混用", "character": "沈砚秋",
        "quote": '沈砚秋说:"这不是自然损坏。"她伸出手。',
    }
    missing = evidence_missing(parsed, record, "红线")
    assert missing is True
    assert parsed.get("unverified_findings", []) == []
    assert parsed["refuted_findings"]


def test_male_client_in_pronoun_quote_does_not_prove_protagonist_drift():
    from core.quality_claim_semantics import _pronoun_evidence_invalid

    record = {
        "rule_id": "pronoun_schizophrenia", "issue": "代词混用",
        "character": "沈砚秋",
        "_task_plan": {"main_character": "沈砚秋", "main_character_pronoun": "她"},
    }
    quote = "沈砚秋看着男人。他结结巴巴地解释，她没有回答。"
    assert _pronoun_evidence_invalid(record, "红线", quote) is True


def test_actual_protagonist_subject_pronoun_conflict_is_not_whitelisted():
    from core.quality_claim_semantics import _pronoun_evidence_invalid

    record = {
        "rule_id": "pronoun_schizophrenia", "issue": "代词混用",
        "character": "沈砚秋",
        "_task_plan": {"main_character": "沈砚秋", "main_character_pronoun": "她"},
    }
    quote = "沈砚秋抬起头，他迅速推开门。她站在原地。"
    assert _pronoun_evidence_invalid(record, "红线", quote) is False
