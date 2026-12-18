"""人物身份/场景连续性候选检测的正负例。"""
from core.granular_revision_engine import GranularRevisionEngine


def test_character_dialing_own_number_is_located():
    text = (
        "林照耳盯着那个缺口看了很久，然后拿起手机，翻到林照耳的号码。\n\n"
        "拇指悬在拨号键上，没按下去。"
    )
    findings = GranularRevisionEngine()._check_identity_continuity(
        text, character_names=["林照耳", "沈薇"],
    )
    assert len(findings) == 1
    finding = findings[0]
    assert finding["target"] == "IDENTITY_CONTINUITY"
    assert "林照耳" in finding["issue"]
    assert finding["position"] >= 0
    assert "号码" in finding["snippet"]
    assert finding["requires_review"] is True


def test_normal_dialing_other_person_and_memory_do_not_fire():
    engine = GranularRevisionEngine()
    normal = [
        "林照耳拿起手机，翻到沈薇的号码，拨了过去。",
        "林照耳想起自己的号码已经换过，便把旧卡收进抽屉。",
        "她在通讯录里找到林照远的号码，犹豫片刻后按下拨号键。",
        "沈薇把自己的电话号码写在纸条上，递给林照耳。",
    ]
    for text in normal:
        assert engine._check_identity_continuity(
            text, character_names=["林照耳", "沈薇", "林照远"],
        ) == []


def test_gateway_attachment_makes_high_confidence_candidate_actionable():
    from core.granular_revision_engine import attach_identity_continuity_candidates

    inspection = {"issues": [], "scores": {"character": 100}}
    content = "林照耳翻到林照耳的号码，拇指悬在拨号键上。"
    attach_identity_continuity_candidates(
        inspection, content, {"characters": [{"name": "林照耳"}]},
    )
    assert len(inspection["revision_suggestions"]) == 1
    assert inspection["advisory_findings"][0]["requires_review"] is True
    assert any("人物身份连续性候选" in item for item in inspection["mechanical_issues"])


def test_missing_character_roster_is_explicitly_unevaluated():
    from core.granular_revision_engine import attach_identity_continuity_candidates

    inspection = {}
    attach_identity_continuity_candidates(inspection, "甲拨通乙的电话。", {})
    assert inspection["unverified"][0]["check"] == "identity_continuity"


def test_real_chapter_six_self_call_evidence_is_detected():
    from pathlib import Path

    path = Path(
        "novel_projects/近未来都市悬疑_作品_04aa1928ff9c/"
        "02_章节/第006章/正文.md"
    )
    if not path.is_file():
        return
    findings = GranularRevisionEngine()._check_identity_continuity(
        path.read_text(encoding="utf-8"), character_names=["林照耳", "沈薇", "林照远"],
    )
    assert any("翻到林照耳的号码" in item["snippet"] for item in findings)


def _fact_chapter(number, content):
    return {"number": number, "content": content}


def _semantic_codes(chapters):
    from core.chapter_continuity_prompt import semantic_continuity_candidates

    return semantic_continuity_candidates(chapters)["findings"]


def test_repeated_same_next_day_appointment_is_review_candidate():
    findings = _semantic_codes([
        _fact_chapter(5, "沈雁说：明天下午两点，档案馆门口见。"),
        _fact_chapter(7, "她又收到消息：档案馆那边约好了，明天下午两点，别迟到。"),
        _fact_chapter(8, "沈雁再次提醒：档案馆明天两点，别迟到。"),
        _fact_chapter(9, "第二天下午两点，她准时到了城建档案馆。"),
    ])
    finding = next(item for item in findings if item["code"] == "repeated_appointment_candidate")
    assert finding["chapters"] == [5, 7, 8, 9]
    assert len(finding["evidence"]) >= 3
    assert "改期" in finding["required_decision"]
    assert finding["auto_rewrite"] is False


def test_cancelled_or_completed_appointment_is_not_missing():
    findings = _semantic_codes([
        _fact_chapter(5, "两人约好周六上午八点在菜场见面。"),
        _fact_chapter(6, "沈雁发来消息：周六的见面取消，改到下周。"),
        _fact_chapter(7, "她周六没有去菜场，直接去了档案馆。"),
    ])
    assert not [item for item in findings if item["code"] == "missing_appointment_followup_candidate"]
    completed = _semantic_codes([
        _fact_chapter(5, "两人约好周六上午八点在菜场见面。"),
        _fact_chapter(6, "周六八点，她准时到了菜场，吴秀英已经在等她。"),
    ])
    assert not [item for item in completed if item["code"] == "missing_appointment_followup_candidate"]


def test_unresolved_near_term_appointment_has_absence_candidate():
    findings = _semantic_codes([
        _fact_chapter(6, "她和吴秀英约好周六上午八点前在菜场见面。"),
        _fact_chapter(7, "接下来几天，她忙于维修录音机，没有提起那次见面。"),
        _fact_chapter(8, "她继续调查名单，没有去菜场。"),
    ])
    finding = next(item for item in findings if item["code"] == "missing_appointment_followup_candidate")
    assert finding["chapters"] == [6, 7, 8]
    assert "赴约" in finding["required_decision"] or "取消" in finding["required_decision"]


def test_same_character_left_right_scar_drift_is_located():
    findings = _semantic_codes([
        _fact_chapter(7, "老韩左手无意识地摸了一下右手腕内侧。"),
        _fact_chapter(7, "他抬起左手腕内侧，那道圆形疤痕露了出来。"),
    ])
    finding = next(item for item in findings if item["code"] == "body_side_drift_candidate")
    assert finding["subject"] == "老韩"
    assert len(finding["evidence"]) >= 2
    assert "左侧还是右侧" in finding["required_decision"]


def test_non_string_granularity_falls_back_to_sentence():
    engine = GranularRevisionEngine()

    assert engine.get_revision_suggestions("普通正文。", granularity=123) == []
    assert engine.get_revision_suggestions("普通正文。", granularity=None) == []


def test_explicit_two_people_with_scars_do_not_share_subject():
    findings = _semantic_codes([
        _fact_chapter(7, "老韩摸了摸右手腕的疤；周德望的左手腕也有一道旧烫伤。"),
    ])
    assert not [item for item in findings if item["code"] == "body_side_drift_candidate"]


def test_same_chapter_near_name_drift_and_explicit_two_people():
    chapters = [_fact_chapter(6, "沈薇接过耳机。沈薇整理名单。沈薇把地址写给她。\n她知道明天两点，沈雁约了她，而沈薇还要验收单编号。")]
    finding = next(item for item in _semantic_codes(chapters) if item["code"] == "character_name_drift_candidate")
    assert {finding["subject"], finding["alias"]} == {"沈薇", "沈雁"}
    assert "同一人" in finding["required_decision"]
    distinct = _semantic_codes([_fact_chapter(6, "沈薇和妹妹沈雁一起进场，两人分别去档案馆和编辑部。")])
    assert not [item for item in distinct if item["code"] == "character_name_drift_candidate"]


def test_incident_anniversary_gap_and_explicit_other_event():
    chapters = [
        _fact_chapter(2, "我在查二十年前地铁三号线的事。"),
        _fact_chapter(6, "正好是地铁三号线事故十周年祭的前后。"),
    ]
    finding = next(item for item in _semantic_codes(chapters) if item["code"] == "anniversary_gap_candidate")
    assert finding["chapters"] == [2, 6]
    assert "另一年" in finding["required_decision"] or "另一事件" in finding["required_decision"]
    distinct = _semantic_codes([
        _fact_chapter(2, "二十年前地铁三号线事故"),
        _fact_chapter(6, "另一年的合同时间轴上，另一事件的十周年祭"),
    ])
    assert not [item for item in distinct if item["code"] == "anniversary_gap_candidate"]
