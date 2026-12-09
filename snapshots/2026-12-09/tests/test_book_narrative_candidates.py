"""全书候选必须区分计划记录、缺失数据、正文事实与作者裁定。"""
from core.book_narrative_candidates import (
    character_arc_candidates,
    cross_chapter_fact_candidates,
)


def _entry(chapter, character, change):
    return {
        "chapter_num": chapter, "characters": [character],
        "state_changes": {character: change}, "summary": "",
    }


def test_no_planned_change_after_threshold_is_review_candidate():
    result = character_arc_candidates(
        [_entry(2, "林夏", "决定离开")], current_chapter=10,
    )
    assert result["status"] == "evaluated"
    assert len(result["candidates"]) == 1
    item = result["candidates"][0]
    assert item["status"] == "candidate" and item["requires_review"] is True
    assert item["chapters_since_planned_change"] == 8
    assert result["verified_facts"] == []
    assert result["literary_quality_verified"] is False


def test_recent_change_is_not_flagged():
    result = character_arc_candidates(
        [_entry(8, "林夏", "开始信任同伴")], current_chapter=10,
    )
    assert result["candidates"] == []


def test_missing_trajectory_is_not_empty_pass():
    result = character_arc_candidates(None, current_chapter=10)
    assert result["status"] == "not_evaluated"
    assert result["candidates"] == []


def _chapter(number, text):
    return {"number": number, "content": text}


def test_incident_month_day_conflict_keeps_all_evidence():
    result = cross_chapter_fact_candidates([
        _chapter(2, "文件抬头写着三号线施工段‘7·14’事件善后处理工作组。"),
        _chapter(9, "照片背面写着‘09.3.14 城北站’，便条写着三月十四号夜班。"),
    ])
    assert result["status"] == "executed_candidate_only"
    assert result["coverage_complete"] is False
    finding = next(item for item in result["findings"] if item["code"] == "incident_date_candidate")
    assert finding["chapters"] == [2, 9]
    assert finding["requires_review"] is True
    assert finding["auto_rewrite"] is False
    assert len(finding["evidence"]) >= 2
    assert all({"chapter", "line", "quote"} <= set(item) for item in finding["evidence"])
    assert "裁定" in finding["required_decision"]


def test_official_death_and_living_account_need_identity_decision():
    result = cross_chapter_fact_candidates([
        _chapter(2, "工程师方建国，官方记录人没了。"),
        _chapter(4, "方建国当年伤得不轻，腿瘸了。"),
        _chapter(6, "方建国赔偿金额改成八万。他老婆吴秀英还在卖豆腐。"),
    ], character_names=["方建国"])
    finding = next(item for item in result["findings"] if item["code"] == "character_life_status_candidate")
    assert finding["subject"] == "方建国"
    assert finding["chapters"] == [2, 4]
    assert "死亡记录" in finding["required_decision"]
    assert any("腿瘸" in item["quote"] for item in finding["evidence"])
    assert all(item["chapter"] != 6 for item in finding["evidence"]), "‘他老婆还在’不能归为方建国在世"


def test_blank_tape_boxes_are_not_a_recorded_audio_failure():
    result = cross_chapter_fact_candidates([
        _chapter(3, "楼道里堆着成箱的空白磁带盒和报废磁头。"),
        _chapter(4, "她播放处理过的音频，用录音机里的干声做基频比对。"),
    ])
    assert not [item for item in result["findings"] if item["code"] == "audio_evidence_chain_candidate"]


def test_linked_amount_chain_revision_is_review_candidate():
    result = cross_chapter_fact_candidates([
        _chapter(6, "吴秀英名下金额栏被手写改成十二万八。\n\n方建国赔偿金额被改成八万，实际到账四万二。\n\n他想着八万改成十二万八，到账四万二，中间那八万六去了哪里。"),
    ], character_names=["方建国", "吴秀英"])
    finding = next(item for item in result["findings"] if item["code"] == "amount_revision_candidate")
    assert finding["chapters"] == [6]
    assert {80000, 128000} <= set(finding["values"])
    assert "科目" in finding["required_decision"]


def test_different_payees_without_linked_accounting_are_not_amount_conflict():
    result = cross_chapter_fact_candidates([
        _chapter(6, "吴秀英名下金额栏被手写改成十二万八。\n\n方建国赔偿金额被改成八万，实际到账四万二。"),
    ], character_names=["方建国", "吴秀英"])
    assert not [item for item in result["findings"] if item["code"] == "amount_revision_candidate"]


def test_unrecordable_voice_then_processed_audio_needs_source_bridge():
    result = cross_chapter_fact_candidates([
        _chapter(2, "示波器上什么也抓不到，录音机没有录下任何声音。"),
        _chapter(4, "她放了一段处理过的音频，拿录音机里的干声与采访样本做基频和降噪比对。"),
    ])
    finding = next(item for item in result["findings"] if item["code"] == "audio_evidence_chain_candidate")
    assert finding["chapters"] == [2, 4]
    assert "音源" in finding["required_decision"]
    assert all(item["quote"] for item in finding["evidence"])


def test_serial_number_distinct_people_and_explicit_reversal_are_suppressed():
    result = cross_chapter_fact_candidates([
        _chapter(2, "底部标签 D3-0714 只是设备序列号。"),
        _chapter(9, "照片背面写着 09.3.14；后文明确解释 7·14 是另一事件的旧称。"),
        _chapter(3, "甲方赔偿金额改成八万；另一户吴秀英的危房补助改成十二万八，是两笔不同款项。"),
        _chapter(4, "档案写方建国已死亡；后来查明死亡记录系伪造，他改名隐居，并非同一人在场。"),
    ], character_names=["方建国", "吴秀英"])
    assert result["findings"] == []


def test_audit_adapter_merges_candidates_without_marking_full_coverage(tmp_path):
    from core.book_final_audit import run_project_audit

    result = run_project_audit(tmp_path, chapters=[
        _chapter(2, "方建国，官方记录人没了。"),
        _chapter(4, "方建国腿瘸了，仍活着。"),
    ])
    characters = result.checks["characters"]
    assert any(item.get("code") == "character_life_status_candidate" for item in characters["findings"])
    assert characters["fact_candidate_audit"]["coverage_complete"] is False
    assert characters["verified"] is False
    assert result.status == "partial"
