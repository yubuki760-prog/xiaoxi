"""P390: health snapshots and history tolerate corrupt persisted telemetry.

A bad ``HealthCheckResult`` row or invalid history limit must not break the
self-healing/status dashboards.  Valid enum values, scores and filtering keep
their existing contract; non-finite scores are clamped to 0..1.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, cast

import pytest

from core.health_monitor import (
    HealthCheckResult,
    HealthCheckType,
    HealthMonitor,
    HealthSnapshot,
    HealthStatus,
)


def test_result_from_dict_bad_enums_and_values() -> None:
    result = HealthCheckResult.from_dict(
        {
            "check_type": "bogus",
            "status": "bogus",
            "component": None,
            "score": float("nan"),
            "message": 7,
            "details": ["bad"],
            "duration_ms": "bad",
        }
    )
    assert result.check_type is HealthCheckType.CUSTOM
    assert result.status is HealthStatus.UNKNOWN
    assert result.component == ""
    assert result.score == 0.0
    assert result.message == "7"
    assert result.details == {}
    assert result.duration_ms == 0.0


@pytest.mark.parametrize("payload", [None, [], "bad"])
def test_result_from_dict_non_mapping(payload: Any) -> None:
    with pytest.raises(ValueError, match="映射"):
        HealthCheckResult.from_dict(payload)


def test_result_score_clamped_and_serialized() -> None:
    high = HealthCheckResult(HealthCheckType.CUSTOM, "c", HealthStatus.HEALTHY, score=7)
    assert high.to_dict()["score"] == 1.0
    low = HealthCheckResult(HealthCheckType.CUSTOM, "c", HealthStatus.HEALTHY, score=-2)
    assert low.to_dict()["score"] == 0.0
    inf = HealthCheckResult(HealthCheckType.CUSTOM, "c", HealthStatus.UNKNOWN, score=float("inf"))
    assert inf.to_dict()["score"] == 0.0


def test_status_comparison_with_unknown_other() -> None:
    assert HealthStatus.HEALTHY < HealthStatus.CRITICAL
    assert HealthStatus.HEALTHY.__lt__(cast(Any, object())) is NotImplemented


def test_history_bad_limit_and_type(tmp_path: Path) -> None:
    monitor = HealthMonitor(persistence_dir=tmp_path)
    monitor._history = [
        HealthSnapshot(
            overall_status=HealthStatus.HEALTHY,
            results=[HealthCheckResult(HealthCheckType.MEMORY, "mem", HealthStatus.HEALTHY)],
        ),
        HealthSnapshot(
            overall_status=HealthStatus.WARNING,
            results=[HealthCheckResult(HealthCheckType.CPU, "cpu", HealthStatus.WARNING)],
        ),
    ]
    assert len(monitor.get_history(cast(Any, None))) == 2  # type: ignore[arg-type]
    assert len(monitor.get_history(limit=cast(Any, "bad"))) == 2  # type: ignore[arg-type]
    assert len(monitor.get_history(limit=1)) == 1
    assert len(monitor.get_history(check_type=cast(Any, "bad"))) == 0  # type: ignore[arg-type]
    memory = monitor.get_history(check_type=HealthCheckType.MEMORY)
    assert len(memory) == 1


def test_register_and_lookup_bad_names(tmp_path: Path) -> None:
    monitor = HealthMonitor(persistence_dir=tmp_path)
    assert monitor.get_check(cast(Any, None)) is None  # type: ignore[arg-type]
    assert monitor.unregister_check(cast(Any, None)) is False  # type: ignore[arg-type]
    monitor.register_check(cast(Any, None))
    assert all(check is not None for check in monitor.list_checks())
    assert monitor.get_component_status(cast(Any, None)) is None


def test_alert_handler_validation_and_bad_result(tmp_path: Path) -> None:
    monitor = HealthMonitor(persistence_dir=tmp_path)
    monitor.add_alert_handler(cast(Any, None))  # type: ignore[arg-type]
    monitor.remove_alert_handler(cast(Any, None))
    monitor._handle_alert(cast(Any, None))  # type: ignore[arg-type]
    assert monitor._alert_handlers == []
