"""Task 11：无大纲 skipped、未复述不扣分、相反证据分层与 checked=False。"""

from core.setting_reconciliation import (
    evaluate_outline_dependent_checks,
    reconcile_setting_facts,
)


def test_missing_outline_skips_instead_of_failing_eight_checks() -> None:
    checked, skipped = evaluate_outline_dependent_checks(None, ["人物动机"] * 8)
    assert checked is False
    assert len(skipped) == 8
    assert all(item["status"] == "skipped" for item in skipped)
    checked_ok, no_skip = evaluate_outline_dependent_checks({"chapter": {}}, ["人物动机"] * 8)
    assert checked_ok is True and no_skip == []


def test_unmentioned_age_or_eye_color_is_not_a_contradiction() -> None:
    result = reconcile_setting_facts(
        [{"name": "年龄", "value": None}, {"name": "瞳色", "value": ""}],
        [{"name": "年龄", "value": 18}, {"name": "瞳色", "value": "黑"}],
    )
    assert result.checked is True
    assert result.conflicts == []
    assert result.score == 100


def test_explicit_opposite_values_are_confirmed_or_candidate() -> None:
    facts = [
        {"name": "年龄", "value": 20, "evidence": "他二十岁", "position": "第2段"},
        {"name": "瞳色", "value": "蓝"},
    ]
    settings = [
        {"name": "年龄", "value": 18, "evidence": "设定卡"},
        {"name": "瞳色", "value": "黑"},
    ]
    result = reconcile_setting_facts(facts, settings)
    assert result.checked is True
    assert [item["status"] for item in result.conflicts] == ["confirmed", "candidate"]
    assert result.score == 84


def test_missing_settings_or_failed_arbitration_is_not_hundred_percent() -> None:
    missing = reconcile_setting_facts([{"name": "年龄", "value": 20}], None)
    assert missing.checked is False and missing.score is None

    def broken_arbitration(fact, expected):
        raise RuntimeError("LLM unavailable")

    result = reconcile_setting_facts(
        [{"name": "瞳色", "value": "蓝", "position": "第1段"}],
        [{"name": "瞳色", "value": "黑"}], arbitration=broken_arbitration,
    )
    assert result.checked is False
    assert result.reason == "arbitration_incomplete"
    assert result.conflicts[0]["status"] == "unverified"
    assert "arbitration_failed" in result.conflicts[0]["reason"]


def test_arbitration_call_budget_is_bounded() -> None:
    calls = []

    def arbitration(fact, expected):
        calls.append(fact["name"])
        return {"checked": True, "contradiction": False}

    facts = [{"name": f"设定{i}", "value": "A"} for i in range(30)]
    settings = [{"name": f"设定{i}", "value": "B"} for i in range(30)]
    result = reconcile_setting_facts(facts, settings, arbitration=arbitration, max_arbitrations=5)
    assert len(calls) == 5
    assert len(result.conflicts) == 25  # 前 5 项经仲裁明确排除，其余保留 candidate
