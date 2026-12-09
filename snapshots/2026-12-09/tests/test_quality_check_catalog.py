"""质检目录、唯一映射与证据真实性契约（TR-1.1/1.2）。"""
from __future__ import annotations

from pathlib import Path

from core.quality_check_catalog import (
    CHECKS,
    catalog_summary,
    validate_catalog,
)
from core.quality_dimension_registry import registered_veto_ids
from core.quality_scoring_rules import BASE_DIMENSIONS

ROOT = Path(__file__).resolve().parents[1]


def test_base_dimensions_and_l0_have_unique_catalog_entries():
    problems = validate_catalog(ROOT)
    assert not problems, problems
    summary = catalog_summary()
    assert len(summary["base_dimension_ids"]) == len(BASE_DIMENSIONS)
    assert registered_veto_ids() <= set(summary["l0_ids"])


def test_active_entries_have_implementation_and_contract_test():
    from core.quality_check_catalog import CHECKS

    missing = [
        item["id"] for item in CHECKS
        if item["status"] == "active"
        and (not item.get("implementation", {}).get("symbol")
             or not item.get("implementation", {}).get("line")
             or not item.get("contract_tests"))
    ]
    assert not missing, f"active 检查缺实现/契约测试: {missing}"


def test_planned_checks_are_counted_separately():
    summary = catalog_summary()
    assert summary["planned"] >= 6
    assert summary["active"] > 20
    assert summary["efficacy_covered"] == 7, "五项全书启发式+密度+声线；不代表语料级准确率"
    assert summary["active"] == 40 and summary["planned"] == 7
    assert summary["aliases"] == 3
    by_id = {item["id"]: item for item in CHECKS}
    assert by_id["cross.timeline_conflict"]["alias_of"] == "book.timeline"
    assert by_id["cross.foreshadow_payoff"]["alias_of"] == "book.foreshadow"
    assert by_id["cross.self_repetition"]["alias_of"] == "book.repetition"
    assert {"chapter", "cross_chapter", "book", "engineering"} <= set(summary["layers"])
