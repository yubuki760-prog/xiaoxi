"""BookRun 显式续跑、目标身份、心跳与项目门闸契约。"""
from __future__ import annotations

import time

import pytest

from core.book_run import (
    BookRunConflictError,
    BookRunLeaseError,
    BookRunRunner,
    BookRunStore,
)
from core.writing_operation_lease import ProjectBusyError, ProjectOperationGate


class SlowAdapter:
    def __init__(self, delay=0.05):
        self.delay = delay
        self.calls = []
        self.finalizations = []

    def generate_chapter(self, run, chapter):
        self.calls.append(chapter)
        time.sleep(self.delay)
        return {"outcome": "formal", "score": 80}

    def finalize(self, run, report):
        self.finalizations.append(run["run_id"])
        return {"audit": "checked", "export": "work_package"}


def _store(tmp_path):
    return BookRunStore(tmp_path / "project")


def _create(store, **overrides):
    values = dict(
        task_id="task-1", start_chapter=1, end_chapter=2, total_chapters=2,
        plan_revision=3, run_id="run-1", metadata={"project_dir": str(store.project_dir)},
    )
    values.update(overrides)
    return store.create(**values)


def test_resume_run_requires_user_stop_cas_and_is_idempotent(tmp_path):
    store = _store(tmp_path)
    _create(store)
    stopped = store.request_stop("run-1", reason="user_request")
    resumed = store.resume_run("run-1", expected_version=stopped["version"], reason="user_resume")
    assert resumed["status"] == "running"
    assert resumed["last_user_stop"]["reason"] == "user_request"
    assert resumed["stop_history"][-1]["reason"] == "user_resume"
    assert resumed["resume_count"] == 1
    with pytest.raises(BookRunConflictError):
        store.resume_run("run-1", expected_version=stopped["version"], reason="duplicate")
    # 已恢复的 running run 不允许重复 resume。
    with pytest.raises(BookRunConflictError):
        store.resume_run("run-1", expected_version=resumed["version"], reason="duplicate")


def test_resume_rejects_completed_and_target_mismatch(tmp_path):
    store = _store(tmp_path)
    run = _create(store)
    with pytest.raises(BookRunConflictError):
        store.resume_run("run-1", expected_version=run["version"], reason="user_resume")
    stopped = store.request_stop("run-1", reason="user_request")
    with pytest.raises(BookRunConflictError):
        store.resume_run(
            "run-1", expected_version=stopped["version"], reason="user_resume",
            expected_target={"start": 1, "end": 99, "total_chapters": 99},
        )


def test_reused_run_identity_must_match_project_task_target_revision(tmp_path):
    store = _store(tmp_path)
    _create(store)
    store.assert_reusable_identity(
        "run-1", task_id="task-1", project_dir=store.project_dir,
        target={"start": 1, "end": 2, "total_chapters": 2}, plan_revision=3,
    )
    with pytest.raises(BookRunConflictError):
        store.assert_reusable_identity(
            "run-1", task_id="task-1", project_dir=store.project_dir,
            target={"start": 1, "end": 3, "total_chapters": 3}, plan_revision=3,
        )
    with pytest.raises(BookRunConflictError):
        store.assert_reusable_identity(
            "run-1", task_id="other", project_dir=store.project_dir,
            target={"start": 1, "end": 2, "total_chapters": 2}, plan_revision=3,
        )
    with pytest.raises(BookRunConflictError):
        store.assert_reusable_identity(
            "run-1", task_id="task-1", project_dir=store.project_dir,
            target={"start": 1, "end": 2, "total_chapters": 2}, plan_revision=4,
        )


def test_runner_heartbeat_renews_lease_during_generation(tmp_path):
    store = _store(tmp_path)
    _create(store, end_chapter=1, total_chapters=1)
    adapter = SlowAdapter(delay=0.25)
    runner = BookRunRunner(
        store, adapter, owner="worker-heartbeat",
        lease_seconds=1, heartbeat_interval=0.05,
    )
    result = runner.run("run-1")
    assert result["status"] == "completed"
    run = store.get("run-1")
    assert run["recovery"]["heartbeat_count"] >= 2
    assert run["fencing_token"] >= 1


def test_old_fencing_token_cannot_commit_after_takeover(tmp_path):
    store = _store(tmp_path)
    _create(store)
    first = store.claim("run-1", owner="old", lease_seconds=0)
    second = store.claim("run-1", owner="new", lease_seconds=60)
    payload = dict(second)
    payload["current_chapter"] = 2
    with pytest.raises(BookRunLeaseError):
        store.commit(
            payload, expected_version=first["version"],
            owner="old", fencing_token=first["fencing_token"],
        )
    assert store.get("run-1")["current_chapter"] == 1


def test_resume_skips_accepted_chapter_without_regenerating(tmp_path):
    store = _store(tmp_path)
    run = _create(store, end_chapter=2, total_chapters=2)
    accepted = dict(run)
    accepted["chapters"] = {"1": {"state": "passed", "accepted": True, "content_hash": "h1"}}
    accepted["current_chapter"] = 2
    accepted["status"] = "stopped_by_user"
    accepted["finalization"] = dict(run["finalization"])
    accepted["finalization"]["replay_required"] = True
    stopped = store.commit(accepted, expected_version=run["version"])
    resumed = store.resume_run("run-1", expected_version=stopped["version"], reason="user_resume")
    assert resumed["chapters"]["1"]["content_hash"] == "h1"

    class Adapter(SlowAdapter):
        def finalize(self, run, report):
            return {"audit": "checked"}

    adapter = Adapter()
    runner = BookRunRunner(store, adapter, owner="resume-worker", lease_seconds=60)
    result = runner.run("run-1")
    assert result["status"] == "completed"
    assert adapter.calls == [2]


def test_runner_uses_project_gate_and_second_runner_is_busy(tmp_path):
    store = _store(tmp_path)
    _create(store, end_chapter=1, total_chapters=1)
    gate = ProjectOperationGate(tmp_path / "runtime")
    lease = gate.acquire(store.project_dir, owner="chat-1", operation="writing.next", timeout=0)
    runner = BookRunRunner(
        store, SlowAdapter(), owner="bookrun-1", project_gate=gate,
        operation_lease=lease,
    )
    # 同一 owner 尚未通过 parent operation 绑定，不得绕过其他操作。
    with pytest.raises(ProjectBusyError):
        runner.run("run-1")
    lease.release()

    other = gate.acquire(store.project_dir, owner="other", operation="writing.full", timeout=0)
    runner = BookRunRunner(
        store, SlowAdapter(), owner="bookrun-2", project_gate=gate,
    )
    with pytest.raises(ProjectBusyError):
        runner.run("run-1")
    other.release()
