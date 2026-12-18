"""BookRun 停止栅栏契约：用户停止后旧 worker 写入被拒绝，收尾不得复活 run。"""

from __future__ import annotations

import pytest

from core.book_run import (
    BookRunConflictError,
    BookRunLeaseError,
    BookRunStore,
)


def make_store(tmp_path):
    return BookRunStore(tmp_path / "project")


def start(store, **overrides):
    params = dict(
        task_id="task-1", start_chapter=1, end_chapter=3,
        total_chapters=3, plan_revision=7,
        metadata={"project_dir": str(store.project_dir)},
    )
    params.update(overrides)
    return store.create(**params)


def test_stopped_by_user_blocks_stale_worker_commit_revival(tmp_path):
    """停止后旧 worker 不得用最新 version 提交陈旧快照复活 run 或推进章节。"""
    store = make_store(tmp_path)
    start(store, run_id="run-1")
    claimed = store.claim("run-1", owner="worker-a", lease_seconds=300)
    token = int(claimed["fencing_token"])
    stale = dict(claimed)
    stale["status"] = "running"
    stale["current_chapter"] = 2
    stopped = store.request_stop("run-1", reason="user_request")
    assert stopped["status"] == "stopped_by_user"
    with pytest.raises(BookRunLeaseError):
        store.commit(
            stale, expected_version=int(stopped["version"]),
            owner="worker-a", fencing_token=token,
        )
    with pytest.raises(BookRunLeaseError):
        store.update(
            "run-1", expected_version=int(store.get("run-1")["version"]),
            mutator=lambda current: current.update(status="running"),
            owner="worker-a", fencing_token=token,
        )
    after = store.get("run-1")
    assert after["status"] == "stopped_by_user"
    assert int(after["current_chapter"]) == 1
    assert after["recovery"]["user_resume_required"] is True


def test_stopping_allows_safe_point_finish_but_no_revival(tmp_path):
    """stopping 仅允许安全点收尾：不得回到 running，停止字段不得丢失。"""
    store = make_store(tmp_path)
    start(store, run_id="run-1")
    claimed = store.claim("run-1", owner="worker-a", lease_seconds=300)
    token = int(claimed["fencing_token"])
    stopping = store.request_stop("run-1", reason="provider_degraded")
    assert stopping["status"] == "stopping"
    payload = dict(store.get("run-1"))
    payload["status"] = "running"
    payload["current_chapter"] = 2
    result = store.commit(
        payload, expected_version=int(payload["version"]),
        owner="worker-a", fencing_token=token,
    )
    assert result["status"] == "stopping"
    assert result["stop_reason"] == "provider_degraded"
    assert result["finalization"]["replay_required"] is True
    assert int(result["current_chapter"]) == 2
    finish = dict(result)
    finish["status"] = "completed"
    done = store.commit(
        finish, expected_version=int(result["version"]),
        owner="worker-a", fencing_token=token,
    )
    assert done["status"] == "completed"


def test_resume_and_new_epoch_allow_writes_again(tmp_path):
    """用户 resume 后新 epoch 允许写入，旧 fencing token 仍被拒绝。"""
    store = make_store(tmp_path)
    start(store, run_id="run-1")
    claimed = store.claim("run-1", owner="worker-a", lease_seconds=300)
    old_token = int(claimed["fencing_token"])
    store.request_stop("run-1", reason="user_request")
    resumed = store.resume_run(
        "run-1", expected_version=int(store.get("run-1")["version"]),
    )
    assert resumed["status"] == "running"
    assert resumed["recovery"]["user_resume_required"] is False
    reepoch = store.claim("run-1", owner="worker-a", lease_seconds=300)
    token = int(reepoch["fencing_token"])
    assert token > old_token
    with pytest.raises(BookRunLeaseError):
        store.commit(
            dict(reepoch, current_chapter=2), expected_version=int(reepoch["version"]),
            owner="worker-a", fencing_token=old_token,
        )
    result = store.commit(
        dict(reepoch, current_chapter=2), expected_version=int(reepoch["version"]),
        owner="worker-a", fencing_token=token,
    )
    assert int(result["current_chapter"]) == 2


def test_request_stop_and_commit_cas_ordering(tmp_path):
    """并发 request_stop 与 commit：CAS 拦旧快照；commit 先落库时停止仍生效。"""
    store = make_store(tmp_path)
    start(store, run_id="run-1")
    claimed = store.claim("run-1", owner="worker-a", lease_seconds=300)
    token = int(claimed["fencing_token"])
    stale_version = int(claimed["version"])
    store.request_stop("run-1", reason="user_request")
    with pytest.raises(BookRunConflictError):
        store.commit(
            dict(claimed), expected_version=stale_version,
            owner="worker-a", fencing_token=token,
        )
    after = store.get("run-1")
    assert after["status"] == "stopped_by_user"

    second = make_store(tmp_path / "second")
    start(second, run_id="run-2")
    claimed2 = second.claim("run-2", owner="worker-a", lease_seconds=300)
    token2 = int(claimed2["fencing_token"])
    progressed = second.commit(
        dict(claimed2, current_chapter=2), expected_version=int(claimed2["version"]),
        owner="worker-a", fencing_token=token2,
    )
    stopped = second.request_stop("run-2", reason="user_request")
    assert stopped["status"] == "stopped_by_user"
    assert int(stopped["current_chapter"]) == 2
    assert stopped["stop_history"][-1]["reason"] == "user_request"
    assert int(stopped["version"]) == int(progressed["version"]) + 1
