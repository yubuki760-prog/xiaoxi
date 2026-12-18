"""人工审核/跳过不等于故障已恢复，统计不得报喜。"""
from __future__ import annotations

import threading

import pytest

from core.enhanced_self_healing import (
    EnhancedSelfHealing,
    FallbackOperation,
    FallbackPlan,
    FallbackStrategy,
    FailureType,
    HealingStatus,
)


@pytest.fixture
def healing(tmp_path, monkeypatch):
    import core.enhanced_self_healing as module

    monkeypatch.setattr(module, "FAILURE_PATTERNS_PATH", tmp_path / "patterns.json")
    monkeypatch.setattr(module, "HEALING_STATE_PATH", tmp_path / "state.json")
    monkeypatch.setattr(module, "HEALING_SESSIONS_PATH", tmp_path / "sessions.jsonl")
    instance = EnhancedSelfHealing.__new__(EnhancedSelfHealing)
    instance._state_lock = threading.RLock()
    instance._patterns = {}
    instance._session_history = []
    instance._stats = {
        "total_sessions": 0,
        "successful_healings": 0,
        "failed_healings": 0,
        "partial_healings": 0,
        "exhausted_fallbacks": 0,
        "by_failure_type": {
            item.value: {"count": 0, "recovered": 0} for item in FailureType
        },
        "by_strategy": {
            strategy.value: {"attempts": 0, "successes": 0}
            for strategy in FallbackStrategy
        },
        "last_updated": "",
    }
    instance._save_patterns = lambda: None
    instance._save_state = lambda: None
    instance._persist_session = lambda session: instance._session_history.append(session)
    instance.detect_failure_pattern = lambda signature: None
    instance.learn_from_failure = lambda analysis, result: None
    return instance


def _plan(strategy: FallbackStrategy) -> FallbackPlan:
    return FallbackPlan(
        fallback_operations=[FallbackOperation(
            strategy=strategy,
            description=strategy.value,
            execution_payload={},
        )],
        max_retries=1,
    )


@pytest.mark.parametrize("strategy", [FallbackStrategy.MANUAL_REVIEW, FallbackStrategy.SKIP_AND_LEARN])
def test_non_recovery_strategy_is_executed_but_not_marked_recovered(healing, strategy):
    result = healing.execute_fallback(_plan(strategy))

    assert result.success is True
    assert result.recovered is False
    assert "未修复" in result.final_outcome or "人工" in result.final_outcome or "跳过" in result.final_outcome


def test_real_patch_strategy_recovery_flag(healing, monkeypatch):
    monkeypatch.setattr(
        healing,
        "_execute_single_fallback",
        lambda op: True,
    )
    result = healing.execute_fallback(_plan(FallbackStrategy.MINIMAL_PATCH))

    assert result.success is True
    assert result.recovered is True


def test_session_manual_review_is_partial_not_success(healing):
    analysis = healing.analyze_failure({"error_message": "ValueError: bad value"})
    plan = _plan(FallbackStrategy.MANUAL_REVIEW)
    healing.generate_fallback_plan = lambda analysis, operation: plan

    session = healing.start_healing_session({"error_message": "ValueError: bad value"})

    assert session.final_status == HealingStatus.PARTIAL_SUCCESS
    assert healing._stats["successful_healings"] == 0
    assert healing._stats["partial_healings"] == 1
    assert healing._stats["failed_healings"] == 1
