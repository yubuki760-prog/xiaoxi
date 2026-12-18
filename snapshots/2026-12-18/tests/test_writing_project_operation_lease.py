"""项目级写入门闸：同项目单写入者、可重入 owner、心跳与陈旧锁保护。"""
from __future__ import annotations

import json

import pytest

from core.writing_operation_lease import (
    ProjectBusyError,
    ProjectOperationGate,
    ProjectOperationLease,
)


def test_same_project_second_operation_busy_and_other_project_independent(tmp_path):
    gate = ProjectOperationGate(tmp_path / "runtime")
    first = gate.acquire(tmp_path / "a", owner="bookrun-1", operation="writing.full")
    assert isinstance(first, ProjectOperationLease)
    assert first.fencing_token > 0
    with pytest.raises(ProjectBusyError) as caught:
        gate.acquire(tmp_path / "a", owner="chat-1", operation="writing.next", timeout=0)
    assert caught.value.current["owner"] == "bookrun-1"
    second = gate.acquire(tmp_path / "b", owner="chat-2", operation="writing.next", timeout=0)
    second.release()
    first.release()
    assert gate.current(tmp_path / "a") is None


def test_same_owner_nested_acquire_reentrant_only_for_same_operation(tmp_path):
    gate = ProjectOperationGate(tmp_path / "runtime")
    outer = gate.acquire(tmp_path / "a", owner="worker-1", operation="bookrun.run")
    nested = gate.acquire(
        tmp_path / "a", owner="worker-1", operation="bookrun.chapter",
        parent_operation_id=outer.operation_id, timeout=0,
    )
    assert nested.operation_id == outer.operation_id
    assert nested.fencing_token == outer.fencing_token
    nested.release()
    assert gate.current(tmp_path / "a") is not None
    outer.release()
    assert gate.current(tmp_path / "a") is None


def test_heartbeat_and_fence_validation(tmp_path):
    gate = ProjectOperationGate(tmp_path / "runtime", lease_seconds=20)
    lease = gate.acquire(tmp_path / "a", owner="worker-1", operation="writing.full")
    old_token = lease.fencing_token
    renewed = gate.heartbeat(lease)
    assert renewed["heartbeat_at"]
    assert gate.valid(lease)
    with pytest.raises(ProjectBusyError):
        gate.acquire(tmp_path / "a", owner="worker-2", operation="recovery", timeout=0)
    lease.release()
    assert not gate.valid(lease)
    assert old_token > 0


def test_stale_lock_requires_dead_process_and_expired_heartbeat(tmp_path):
    runtime = tmp_path / "runtime"
    gate = ProjectOperationGate(runtime, lease_seconds=1)
    project = tmp_path / "a"
    lease = gate.acquire(project, owner="dead-worker", operation="writing.full")
    record_path = gate.record_path(project)
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["pid"] = 99999999
    record["process_created_at"] = "2000-01-01T00:00:00+00:00"
    record["heartbeat_at"] = "2000-01-01T00:00:00+00:00"
    record["expires_at"] = "2000-01-01T00:00:00+00:00"
    record_path.write_text(json.dumps(record), encoding="utf-8")
    replacement = ProjectOperationGate(runtime, lease_seconds=1)
    new = replacement.acquire(project, owner="new-worker", operation="recovery", timeout=0.1)
    assert new.fencing_token > lease.fencing_token
    assert not replacement.valid(lease)
    new.release()


def test_live_process_expired_lock_is_not_stolen(tmp_path):
    runtime = tmp_path / "runtime"
    gate = ProjectOperationGate(runtime, lease_seconds=1)
    project = tmp_path / "a"
    lease = gate.acquire(project, owner="live-worker", operation="writing.full")
    record_path = gate.record_path(project)
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["heartbeat_at"] = "2000-01-01T00:00:00+00:00"
    record["expires_at"] = "2000-01-01T00:00:00+00:00"
    record_path.write_text(json.dumps(record), encoding="utf-8")
    replacement = ProjectOperationGate(runtime, lease_seconds=1)
    with pytest.raises(ProjectBusyError):
        replacement.acquire(project, owner="new-worker", operation="recovery", timeout=0)
    lease.release()


def test_context_releases_on_exception(tmp_path):
    gate = ProjectOperationGate(tmp_path / "runtime")
    with pytest.raises(RuntimeError):
        with gate.operation(tmp_path / "a", owner="worker", operation="writing.full"):
            raise RuntimeError("generation failed")
    assert gate.current(tmp_path / "a") is None


def test_corrupt_fencing_token_does_not_block_stale_reclaim(tmp_path):
    runtime = tmp_path / "runtime"
    project = tmp_path / "a"
    gate = ProjectOperationGate(runtime, lease_seconds=1)
    lease = gate.acquire(project, owner="dead-worker", operation="writing.full")
    path = gate.record_path(project)
    record = json.loads(path.read_text(encoding="utf-8"))
    record.update({
        "fencing_token": "not-an-int",
        "pid": 99999999,
        "expires_at": "2000-01-01T00:00:00+00:00",
    })
    path.write_text(json.dumps(record), encoding="utf-8")

    replacement = ProjectOperationGate(runtime, lease_seconds=1)
    new = replacement.acquire(project, owner="new-worker", operation="recovery", timeout=0)
    assert new.fencing_token > 0
    assert not replacement.valid(lease)
    new.release()


def test_corrupt_fencing_token_invalidates_heartbeat_and_valid_without_value_error(tmp_path):
    gate = ProjectOperationGate(tmp_path / "runtime")
    project = tmp_path / "a"
    lease = gate.acquire(project, owner="worker", operation="writing.full")
    path = lease.record_path
    record = json.loads(path.read_text(encoding="utf-8"))
    record["fencing_token"] = None
    path.write_text(json.dumps(record), encoding="utf-8")

    assert gate.valid(lease) is False
    with pytest.raises(ProjectBusyError):
        gate.heartbeat(lease)
    gate.release(lease)


def test_negative_lease_seconds_are_clamped(tmp_path):
    gate = ProjectOperationGate(tmp_path / "runtime", lease_seconds=-100)
    assert gate.lease_seconds == 5
