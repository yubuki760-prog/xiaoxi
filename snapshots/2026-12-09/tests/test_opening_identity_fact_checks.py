from core.opening_fact_checks import opening_identity_findings

PLAN = {"main_character": "沈砚秋", "main_character_pronoun": "她"}


def test_detects_confirmed_pronoun_conflict_near_known_protagonist():
    text = "沈砚秋放下镊子。他的手指停在怀表盖上，随后再次用力。"
    findings = opening_identity_findings(text, PLAN)
    assert len(findings) == 1
    assert findings[0]["requires_review"] is True
    assert "沈砚秋" in findings[0]["issue"]


def test_other_male_character_and_plural_pronouns_do_not_trigger():
    text = "沈砚秋抬起头。陈默站在门口，他手里拿着档案。他们身后的其他人没有说话。"
    assert opening_identity_findings(text, PLAN) == []


def test_unknown_pronoun_is_not_guessed():
    text = "沈砚秋放下镊子。他的手指停在怀表盖上。"
    assert opening_identity_findings(text, {"main_character": "沈砚秋"}) == []


def test_confirmed_pronoun_is_checked_after_chapter_one_and_on_rewrites():
    from core.opening_fact_checks import attach_opening_identity_findings

    result = {"passed": True, "issues": []}
    attach_opening_identity_findings(result, "沈砚秋站起，他推开门。", 5, PLAN)
    assert result["passed"] is False
    assert result["identity_findings"][0]["chapter"] == 5
    assert result["identity_findings"][0]["type"] == "character_pronoun_contract"
