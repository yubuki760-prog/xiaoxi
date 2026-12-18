"""Task 11 剩余接线：手动评估大纲检查与真实设定总账对账。"""

from __future__ import annotations

import json

import pytest

from core import setting_reconciliation
from core.ai_controller import (
    _chapter_eval_base_feedback,
    _chapter_eval_inspect,
    _chapter_eval_unverifiable_text,
)


class _Inspector:
    def __init__(self, result=None):
        self.kwargs = {}
        self.result = result or {"score": 100, "issues": [], "unverifiable_checks": ["timeline"]}

    def inspect_chapter(self, content, chapter_num, quality_rules, task_plan, outline_data=None):
        self.kwargs = {"outline_data": outline_data, "task_plan": task_plan}
        return dict(self.result)


class _OutlineManager:
    def __init__(self, outline):
        self.outline = outline
        self.requested = []

    def get_outline(self, task_id):
        self.requested.append(task_id)
        return self.outline


class _Host:
    def __init__(self, outline=None, project_dir="", arbitrator=None, loader=None):
        self.quality_inspector = _Inspector()
        self.outline_manager = _OutlineManager(outline)
        self.current_task_id = "t1"
        self.setting_arbitrator = arbitrator
        self.setting_reconciliation_loader = loader
        self._log = lambda *args, **kwargs: None


@pytest.fixture(autouse=True)
def _isolated_quality_rules(monkeypatch):
    monkeypatch.setattr("core.ai_controller._chapter_eval_load_quality_rules", lambda: {})


def _write_ledger(tmp_path, cards):
    system_dir = tmp_path / "system"
    system_dir.mkdir(parents=True, exist_ok=True)
    (system_dir / "setting_ledger.json").write_text(
        json.dumps({"setting_cards": cards}, ensure_ascii=False), encoding="utf-8",
    )
    return str(tmp_path)


def _character_card(summary="林远，十八岁，瞳色是黑色的眼睛。", evidence=""):
    return {
        "id": "character_lin",
        "name": "林远",
        "card_type": "character",
        "summary": summary,
        "evidence": evidence,
        "detail": {"summary": summary},
    }


def test_outline_dependent_checks_are_shared_and_eight_when_missing() -> None:
    present = _Host({"chapters": [{"chapter_num": 1}]})
    result, error = _chapter_eval_inspect(present, "正文", 1, {"task_id": "t1"})
    assert error == ""
    assert result["outline_checks_checked"] is True
    assert result["outline_dependent_checks"] == []
    assert "_outline_skipped" not in result
    assert not (set(result.get("unverifiable_checks") or []) & set(setting_reconciliation.OUTLINE_DEPENDENT_CHECKS))

    missing = _Host(None)
    result, error = _chapter_eval_inspect(missing, "正文", 1, {"task_id": "t1"})
    assert error == ""
    assert result["outline_checks_checked"] is False
    skipped = result["outline_dependent_checks"]
    assert len(skipped) == 8
    assert {item["check"] for item in skipped} == set(setting_reconciliation.OUTLINE_DEPENDENT_CHECKS)
    assert all(item["status"] == "skipped" and item["reason"] == "outline_missing" for item in skipped)
    assert set(setting_reconciliation.OUTLINE_DEPENDENT_CHECKS).issubset(result["unverifiable_checks"])
    assert len(result["unverifiable_checks"]) == len(set(result["unverifiable_checks"]))
    feedback = _chapter_eval_base_feedback(1, result)
    assert "得分 100/100" not in feedback
    assert "大纲依赖检查未完成" in feedback


def test_manual_evaluation_prefers_shared_generation_outline_context() -> None:
    host = _Host({"chapters": []})
    shared = {"chapters": [{"chapter_num": 1}], "world_setting": "共享设定"}
    calls = []

    def build_context(task_id, task_plan):
        calls.append((task_id, task_plan))
        return shared

    host._gcb_build_outline_context = build_context
    task_plan = {"task_id": "t1", "world_setting": "共享设定"}
    result, error = _chapter_eval_inspect(host, "正文", 1, task_plan)
    assert error == ""
    assert calls == [("t1", task_plan)]
    assert host.quality_inspector.kwargs["outline_data"] is shared
    assert host.outline_manager.requested == []
    assert result["outline_checks_checked"] is True


def test_real_ledger_unmentioned_attributes_are_unverified_not_conflicts(tmp_path) -> None:
    project_dir = _write_ledger(tmp_path, [_character_card()])
    host = _Host(project_dir=project_dir)
    content = "林远推门走进大堂，没有谈及自己的年龄，也没有谈及瞳色。"

    result, error = _chapter_eval_inspect(
        host, content, 1, {"task_id": "t1", "project_dir": project_dir},
    )

    assert error == ""
    reconciliation = result["reconciliation"]
    assert reconciliation["checked"] is True
    assert reconciliation["score"] == 100
    assert reconciliation["conflicts"] == []
    assert {item["attribute"] for item in reconciliation["unverified_attributes"]} == {"年龄", "瞳色"}
    feedback = _chapter_eval_base_feedback(1, result)
    assert "得分 100/100" not in feedback
    assert "未观察" in feedback
    text = _chapter_eval_unverifiable_text(result)
    assert "未核实" in text
    assert "不构成全量通过" in text


def test_real_ledger_explicit_opposite_values_create_conflicts(tmp_path) -> None:
    project_dir = _write_ledger(tmp_path, [_character_card()])
    host = _Host(project_dir=project_dir)
    content = "林远今年二十岁，一双蓝色的眼睛在灯下格外显眼。"

    result, error = _chapter_eval_inspect(
        host, content, 1, {"task_id": "t1", "project_dir": project_dir},
    )

    assert error == ""
    reconciliation = result["reconciliation"]
    assert reconciliation["checked"] is True
    assert reconciliation["score"] < 100
    assert {item["attribute"] for item in reconciliation["conflicts"]} == {"年龄", "瞳色"}
    assert all(item["status"] in {"confirmed", "candidate"} for item in reconciliation["conflicts"])
    assert all(item["observed"] != item["expected"] for item in reconciliation["conflicts"])
    by_attribute = {item["attribute"]: item for item in reconciliation["conflicts"]}
    assert by_attribute["年龄"]["observed"] == "20"
    assert by_attribute["年龄"]["expected"] == "18"
    assert by_attribute["瞳色"]["observed"] == "蓝"
    assert by_attribute["瞳色"]["expected"] == "黑"
    assert all(item["evidence"] for item in reconciliation["conflicts"])
    assert len(reconciliation["confirmed_conflicts"]) + len(reconciliation["candidate_conflicts"]) == 2
    assert reconciliation["unverified_attributes"] == []
    feedback = _chapter_eval_base_feedback(1, result)
    assert "得分 100/100" not in feedback
    assert "设定对账 92/100" in feedback


def test_age_in_backstory_is_not_treated_as_current_contradiction(tmp_path) -> None:
    project_dir = _write_ledger(tmp_path, [_character_card()])
    result = setting_reconciliation.reconcile_chapter_content(
        "林远回忆起自己八岁那年的往事，那时他还住在乡下。", project_dir,
    )
    assert result.checked is True
    assert result.conflicts == []
    assert {item["attribute"] for item in result.unverified_attributes} == {"年龄", "瞳色"}


def test_current_age_with_temporal_clause_and_duplicate_eye_pattern(tmp_path) -> None:
    project_dir = _write_ledger(tmp_path, [_character_card()])
    result = setting_reconciliation.reconcile_chapter_content(
        "林远今年二十岁，这时他抬起头，瞳色是蓝色的眼睛。", project_dir,
    )
    assert result.checked is True
    by_attribute = {item["attribute"]: item for item in result.conflicts}
    assert set(by_attribute) == {"年龄", "瞳色"}
    assert by_attribute["年龄"]["observed"] == "20"
    assert by_attribute["瞳色"]["observed"] == "蓝"
    assert len(result.conflicts) == 2


def test_attribute_in_paragraph_with_two_characters_is_attributed_to_nearest(tmp_path) -> None:
    first = _character_card()
    second = _character_card(summary="林霜，十八岁，瞳色黑色。")
    second["id"] = "character_lin_shuang"
    second["name"] = "林霜"
    project_dir = _write_ledger(tmp_path, [first, second])
    result = setting_reconciliation.reconcile_chapter_content(
        "林远与林霜一同进门，林霜今年二十岁，一双蓝色的眼睛格外显眼。", project_dir,
    )
    assert result.checked is True
    assert result.conflicts
    assert {item["entity"] for item in result.conflicts} == {"林霜"}
    assert {item["attribute"] for item in result.conflicts} == {"年龄", "瞳色"}


def test_empty_ledger_checked_false_and_feedback_is_not_fake_pass(tmp_path) -> None:
    host = _Host(project_dir=str(tmp_path))
    result, error = _chapter_eval_inspect(
        host, "正文", 1, {"task_id": "t1", "project_dir": str(tmp_path)},
    )

    assert error == ""
    reconciliation = result["reconciliation"]
    assert reconciliation["checked"] is False
    assert reconciliation["score"] is None
    assert reconciliation["reason"] == "settings_missing_or_empty"
    text = _chapter_eval_unverifiable_text(result)
    assert "设定对账未完成" in text and "settings_missing_or_empty" in text
    feedback = _chapter_eval_base_feedback(1, result)
    assert "得分 100/100" not in feedback
    assert "设定对账未完成" in feedback


def test_settings_read_failure_and_arbitration_failure_are_visible(tmp_path) -> None:
    def broken_loader(_project_dir):
        raise OSError("ledger locked")

    failed = setting_reconciliation.reconcile_chapter_content(
        "正文", str(tmp_path), settings_loader=broken_loader,
    )
    assert failed.checked is False
    assert failed.score is None
    assert failed.reason.startswith("settings_read_failed:")

    project_dir = _write_ledger(tmp_path, [_character_card(evidence="")])

    def broken_arbitration(_fact, _expected):
        raise RuntimeError("no arbiter")

    host = _Host(project_dir=project_dir, arbitrator=broken_arbitration)
    content = "林远今年二十岁。"
    result, error = _chapter_eval_inspect(
        host, content, 1, {"task_id": "t1", "project_dir": project_dir},
    )
    assert error == ""
    reconciliation = result["reconciliation"]
    assert reconciliation["checked"] is False
    assert reconciliation["reason"] == "arbitration_incomplete"
    assert reconciliation["conflicts"][0]["status"] == "unverified"
    assert "arbitration_failed" in reconciliation["conflicts"][0]["reason"]
    assert "arbitration_incomplete" in _chapter_eval_unverifiable_text(result)


def test_task_plan_setting_cards_are_used_without_project_dir() -> None:
    host = _Host()
    task_plan = {"task_id": "t1", "setting_cards": [_character_card()]}
    result, error = _chapter_eval_inspect(host, "林远今年二十岁。", 1, task_plan)
    assert error == ""
    assert result["reconciliation"]["checked"] is True
    assert [item["attribute"] for item in result["reconciliation"]["conflicts"]] == ["年龄"]


def test_project_ledger_takes_priority_over_task_plan_cards(tmp_path) -> None:
    project_dir = _write_ledger(tmp_path, [_character_card()])
    calls = []

    def tracking_loader(path):
        calls.append(path)
        return setting_reconciliation.load_project_ledger(path)

    host = _Host(project_dir=project_dir, loader=tracking_loader)
    task_plan = {
        "task_id": "t1", "project_dir": project_dir,
        "setting_cards": [{"name": "计划卡", "summary": "计划卡年龄九十岁。"}],
    }
    result, error = _chapter_eval_inspect(host, "林远今年二十岁。", 1, task_plan)
    assert error == ""
    assert calls == [project_dir]
    assert result["reconciliation"]["conflicts"][0]["entity"] == "林远"


def test_overall_score_also_cannot_hide_incomplete_verification() -> None:
    eval_res = {
        "overall_score": 100,
        "issues": [],
        "outline_checks_checked": False,
        "reconciliation": {"checked": False, "reason": "settings_missing_or_empty"},
    }
    feedback = _chapter_eval_base_feedback(1, eval_res)
    assert "得分 100/100" not in feedback
    assert "大纲依赖检查未完成" in feedback
    assert "设定对账未完成" in feedback


def test_no_arbitrator_is_explicitly_marked_not_configured(tmp_path) -> None:
    project_dir = _write_ledger(tmp_path, [_character_card(evidence="")])
    result = setting_reconciliation.reconcile_chapter_content(
        "林远今年二十岁。", project_dir,
    )
    assert result.checked is True
    assert result.arbitration_status == "not_configured"
    assert result.conflicts[0]["status"] == "candidate"
