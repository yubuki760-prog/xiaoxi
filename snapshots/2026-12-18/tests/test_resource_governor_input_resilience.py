"""P397: resource accounting stays valid for corrupt values and rapid calls.

Quotas and semaphores protect generation and cleanup paths.  Invalid amounts,
timeouts or limits must not create negative usage, duplicate IDs or threads
that cannot be stopped; valid allocations and ordering remain unchanged.
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any, cast

import pytest

from core.resource_governor import (
    ResourceGovernor,
    ResourceLimitPolicy,
    ResourceQuota,
    ResourceType,
    reset_resource_governor,
)


@pytest.fixture
def governor(monkeypatch: pytest.MonkeyPatch) -> Iterator[ResourceGovernor]:
    reset_resource_governor()
    instance = ResourceGovernor()
    monkeypatch.setattr(
        instance,
        "_get_current_usage",
        lambda resource_type: instance._allocated_total(resource_type),
    )
    instance._quotas = {}
    instance.set_quota(ResourceQuota(
        resource_type=ResourceType.MEMORY,
        limit=100.0,
        warning_threshold=80.0,
        policy=ResourceLimitPolicy.SOFT_LIMIT,
    ))
    yield instance
    instance.stop()
    reset_resource_governor()


@pytest.mark.parametrize("amount", [None, "8", float("nan"), float("inf"), -1.0])
def test_allocate_rejects_invalid_amount(
    governor: ResourceGovernor, amount: Any
) -> None:
    assert governor.allocate(ResourceType.MEMORY, amount, owner="bad") is None
    assert governor.get_allocation_summary() == {}
    quota = governor.get_quota(ResourceType.MEMORY)
    assert quota is not None
    assert quota.current_usage == 0


def test_allocate_bad_timeout_does_not_lose_record(governor: ResourceGovernor) -> None:
    allocation = governor.allocate(
        ResourceType.MEMORY, 5.0, timeout=cast(Any, "soon")
    )
    assert allocation is not None
    assert allocation.expires_at is None
    assert governor.release(allocation.allocation_id) is True


def test_allocation_ids_unique_within_same_millisecond(
    governor: ResourceGovernor, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("core.resource_governor.time.time", lambda: 1_700_000_000.0)
    first = governor.allocate(ResourceType.MEMORY, 1.0, owner="a")
    second = governor.allocate(ResourceType.MEMORY, 1.0, owner="b")
    assert first is not None
    assert second is not None
    assert first.allocation_id != second.allocation_id
    assert len(governor._allocations) == 2
    assert governor.release(first.allocation_id) is True
    assert governor.release(second.allocation_id) is True


def test_release_keeps_usage_consistent(governor: ResourceGovernor) -> None:
    first = governor.allocate(ResourceType.MEMORY, 10.0, owner="a")
    second = governor.allocate(ResourceType.MEMORY, 5.0, owner="b")
    assert first is not None
    assert second is not None
    quota = governor.get_quota(ResourceType.MEMORY)
    assert quota is not None
    assert quota.current_usage == 15.0
    assert governor.release(first.allocation_id) is True
    assert quota.current_usage == 5.0
    assert governor.release(second.allocation_id) is True
    assert quota.current_usage == 0.0


def test_unknown_and_bad_quota_lookup(governor: ResourceGovernor) -> None:
    assert governor.allocate(cast(Any, None), 1.0) is None
    assert governor.get_quota(cast(Any, "memory")) is None
    assert governor.release(cast(Any, None)) is False


def test_concurrency_invalid_arguments(governor: ResourceGovernor) -> None:
    assert governor.acquire_concurrency_slot(
        "cpu", max_concurrent=0, timeout=0.01
    ) is False
    assert governor.acquire_concurrency_slot(
        "cpu", max_concurrent=1, timeout=cast(Any, "soon")
    ) is False
    assert governor.acquire_concurrency_slot("cpu", max_concurrent=-2) is False


def test_start_bad_interval_and_stats_shape(governor: ResourceGovernor) -> None:
    governor.start(interval=cast(Any, None))
    assert governor._running is True
    governor.stop()
    governor._usage_stats[ResourceType.MEMORY] = [
        {"usage": 2.0},
        {"usage": 4.0},
    ]
    summary = governor.get_usage_stats(ResourceType.MEMORY)
    assert summary["current"] == 4.0
    assert summary["average"] == 3.0
    assert summary["peak"] == 4.0
    assert governor.get_usage_stats(cast(Any, "bad")) == {}
