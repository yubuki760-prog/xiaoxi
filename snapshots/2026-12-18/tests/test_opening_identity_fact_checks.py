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


def test_interrupting_male_client_is_object_not_protagonist_pronoun_drift():
    text = "“手臂坏了才来找你的。”沈砚秋打断了他。她拔掉数据线，继续检查日志。"
    assert opening_identity_findings(text, PLAN) == []


def test_other_tools_phrase_is_not_male_pronoun_conflict():
    text = "沈砚秋拔掉数据线，抓起防尘罩盖住工作台上的其他工具。"
    assert opening_identity_findings(text, PLAN) == []


def test_director_note_is_not_first_prose_paragraph():
    from core.chapter_prose_view import prose_paragraphs

    content = "<director_note>节奏：由静转急。</director_note>\n\n雨夜，沈砚秋推开维修间的门。"
    paragraphs = prose_paragraphs(content)
    assert len(paragraphs) == 1
    assert paragraphs[0].startswith("雨夜")
    assert "director_note" not in paragraphs[0]


def test_real_workshop_rain_scene_is_not_reported_as_missing_scene():
    """真实 call_0163：首段已有雨夜、回廊、工作台，旧词表却判“缺少场景”。"""
    from core.quality_inspector import QualityInspector

    content = (
        "<director_note>节奏由静转急。</director_note>\n\n"
        "雨夜的湿气顺着旧物回廊的缝隙渗进来，落在沈砚秋的肩头。"
        "工作台上的台灯发出低鸣，将机械义肢照得泛着冷光。\n\n"
        "她伸出手，捏住接口盖。"
    )
    result = QualityInspector()._rule_based_opening_check(content, 1)
    assert "缺少明确的场景描写" not in str(result.get("issue") or "")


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
