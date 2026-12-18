"""P323: invalid context budgets must not crash chapter-context assembly."""

from __future__ import annotations

import pytest

from core.context_integrity_engine import ContextIntegrityEngine


@pytest.mark.parametrize("budget", [None, "bad", float("nan"), float("inf")])
def test_retain_invalid_budget_does_not_raise(budget):
    engine = ContextIntegrityEngine()
    context = {"plot": "正文" * 100}

    retained, report = engine.retain(context, budget)

    assert isinstance(retained, dict)
    assert report.max_tokens == 0


def test_retain_non_mapping_context_returns_empty_report_budget():
    engine = ContextIntegrityEngine()

    retained, report = engine.retain("bad", 100)

    assert retained == "bad"
    assert report.max_tokens == 100


@pytest.mark.parametrize("fraction", [None, "bad", float("nan"), -1, 5])
def test_ledger_fraction_is_bounded(fraction):
    engine = ContextIntegrityEngine()

    budget = engine.resolve_ledger_budget(fraction=fraction, floor=100, ceil=200)

    assert 100 <= budget <= 200


def test_ledger_invalid_floor_ceil_do_not_raise():
    engine = ContextIntegrityEngine()

    assert engine.resolve_ledger_budget(floor="bad", ceil=None) >= 0


def test_retain_normal_large_budget_still_skips():
    engine = ContextIntegrityEngine()
    context = {"plot": "正文"}

    retained, report = engine.retain(context, 10000)

    assert retained is context
    assert report.skipped is True


def test_retain_zero_budget_preserves_business_key_and_deletes_disposable():
    engine = ContextIntegrityEngine()
    context = {"plot": "正文", "debug_dump": "临时数据"}

    retained, report = engine.retain(context, 0)

    assert "plot" in retained
    assert "debug_dump" not in retained
    assert "debug_dump" in report.deleted
    assert retained["_context_integrity_report"]["max_tokens"] == 0


def test_render_invalid_budget_returns_truncation_marker():
    engine = ContextIntegrityEngine()

    result = engine.render_with_salvage("第一段\n第二段", None)

    assert "截断" in result
