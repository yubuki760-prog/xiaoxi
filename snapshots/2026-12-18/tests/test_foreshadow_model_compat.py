"""旧伏笔存档缺字段或含已删除键时仍应恢复，链条进度不得为负或超过1。"""
from __future__ import annotations

import pytest

from core.foreshadowing_models import (
    ForeshadowingChain,
    ForeshadowingSeed,
    PayoffEvent,
    PayoffLink,
)


@pytest.mark.parametrize("model", [ForeshadowingSeed, PayoffEvent, PayoffLink, ForeshadowingChain])
def test_from_dict_ignores_unknown_and_fills_missing_defaults(model):
    text_field = "notes" if model is PayoffLink else "description"
    record = model.from_dict({text_field: "旧记录", "obsolete_field": "drop me"})
    assert getattr(record, text_field) == "旧记录"
    assert not hasattr(record, "obsolete_field")
    assert record.to_dict()


def test_seed_missing_new_list_and_scores_get_safe_defaults():
    seed = ForeshadowingSeed.from_dict({"seed_id": "s1", "chapter_planted": 3})
    assert seed.linked_payoff_ids == []
    assert seed.keywords == []
    assert seed.importance_score == 0.5
    assert seed.seed_id == "s1"


def test_chain_progress_clamps_invalid_totals_and_overcompletion():
    assert ForeshadowingChain(total_expected_payoffs=0, current_payoffs=2).progress == 0.0
    assert ForeshadowingChain(total_expected_payoffs=-1, current_payoffs=2).progress == 0.0
    assert ForeshadowingChain(total_expected_payoffs=2, current_payoffs=3).progress == 1.0
    assert ForeshadowingChain(total_expected_payoffs=4, current_payoffs=1).progress == 0.25


def test_non_dict_record_is_rejected_by_loader_boundary():
    with pytest.raises((TypeError, AttributeError)):
        ForeshadowingSeed.from_dict(None)
