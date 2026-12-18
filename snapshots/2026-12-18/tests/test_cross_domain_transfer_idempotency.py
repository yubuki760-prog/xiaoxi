"""跨领域迁移必须可去重，结果重复回报不得重复训练统计。"""
from __future__ import annotations

import threading

import pytest

from core.cross_domain_learning_bridge import (
    CrossDomainLearningBridge,
    LearningTransfer,
    TransferablePattern,
)


@pytest.fixture
def bridge(tmp_path):
    instance = CrossDomainLearningBridge.__new__(CrossDomainLearningBridge)
    instance._data_dir = tmp_path
    instance._data_lock = threading.RLock()
    instance._patterns = {}
    instance._mappings = {}
    instance._transfers = {}
    instance._domain_knowledge = {}
    instance._pattern_index = {}
    instance._domain_pattern_index = {}
    instance._builtin_defs = {p["pattern_type"]: p for p in []}
    instance._stats = {
        "total_patterns_extracted": 0,
        "total_mappings_created": 0,
        "total_transfers_executed": 0,
        "total_successful_transfers": 0,
        "total_failed_transfers": 0,
        "cross_domain_insights_generated": 0,
    }
    instance._save_state = lambda: None
    return instance


def _pattern():
    return TransferablePattern(
        pattern_id="p1",
        source_domain="evolution",
        source_description="小步验证更安全",
        pattern_type="incremental",
        applicability_domains=["novel"],
        confidence=0.8,
    )


def test_same_pattern_and_domains_generate_stable_transfer_id():
    first = LearningTransfer.generate_id("evolution", "novel", "p1")
    second = LearningTransfer.generate_id("evolution", "novel", "p1")

    assert first == second


def test_transfer_twice_reuses_record_and_knowledge_strategy(bridge):
    pattern = _pattern()

    first = bridge.transfer_pattern(pattern, "novel")
    second = bridge.transfer_pattern(pattern, "novel")

    assert first.transfer_id == second.transfer_id
    assert len(bridge._transfers) == 1
    assert len(bridge._domain_knowledge["novel"].strategies) == 1
    assert bridge._stats["total_transfers_executed"] == 1


def test_duplicate_success_outcome_is_counted_once(bridge):
    transfer = bridge.transfer_pattern(_pattern(), "novel")

    bridge.record_transfer_outcome(transfer.transfer_id, True, {"impact_score": 0.7})
    bridge.record_transfer_outcome(transfer.transfer_id, True, {"impact_score": 0.7})

    assert transfer.pattern_transferred.times_applied == 1
    assert transfer.pattern_transferred.times_successful == 1
    assert bridge._stats["total_successful_transfers"] == 1


def test_conflicting_outcome_cannot_silently_recount(bridge):
    transfer = bridge.transfer_pattern(_pattern(), "novel")
    bridge.record_transfer_outcome(transfer.transfer_id, True)
    bridge.record_transfer_outcome(transfer.transfer_id, False)

    assert transfer.outcome == "success"
    assert transfer.pattern_transferred.times_applied == 1
    assert bridge._stats["total_failed_transfers"] == 0
