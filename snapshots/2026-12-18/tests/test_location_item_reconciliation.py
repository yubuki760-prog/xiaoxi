"""地点/物品显式状态 diff 的正负例与缺失语义。"""
from core.location_item_reconciliation import location_item_conflicts


def _fp(chapter, location=None, items=None, time=None):
    state = {"location": location, "possessions": items}
    if time is not None:
        state["time"] = time
    return {"chapter_num": chapter, "character_states": {"林夏": state}}


def test_same_time_location_jump_is_candidate():
    result = location_item_conflicts([
        _fp(1, "西门", ["工牌"], time="黄昏"),
        _fp(2, "北港", ["工牌"], time="黄昏"),
    ])
    codes = {item["code"] for item in result["findings"]}
    assert "location_jump_same_time" in codes
    assert result["status"] == "evaluated"
    assert all(item["requires_review"] for item in result["findings"])


def test_normal_location_change_without_same_time_is_not_flagged():
    result = location_item_conflicts([
        _fp(1, "西门", ["工牌"]), _fp(2, "北港", ["工牌"]),
    ])
    assert result["findings"] == []


def test_vanished_possession_is_candidate_but_can_be_transferred():
    result = location_item_conflicts([
        _fp(1, "西门", ["工牌", "钥匙"]), _fp(2, "西门", ["钥匙"]),
    ])
    assert len(result["findings"]) == 1
    assert result["findings"][0]["code"] == "possession_vanished_without_transfer"
    assert result["findings"][0]["missing"] == ["工牌"]


def test_unattributed_extractions_do_not_fabricate_character_state():
    from types import SimpleNamespace

    from core.narrative_coherence_engine import (
        _nce_fp_apply_locations,
        _nce_fp_apply_possessions,
    )

    fingerprint = SimpleNamespace(
        ending_location="", character_states={"林夏": {"location": "", "possessions": ["旧钥匙"]}},
    )
    _nce_fp_apply_locations(fingerprint, ["西门", "北港"])
    _nce_fp_apply_possessions(fingerprint, ["工牌"])
    state = fingerprint.character_states["林夏"]
    assert fingerprint.ending_location == "北港"
    assert state["location"] == ""
    assert state["possessions"] == ["旧钥匙"]


def test_missing_state_is_unverified_not_clean_pass():
    result = location_item_conflicts([{"chapter_num": 1, "character_states": {}}])
    assert result["status"] == "not_evaluated"
    assert result["unverified_chapters"] == 1 and result["findings"] == []
