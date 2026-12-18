"""BookRun 复用身份校验 + 用户 resume 租约清理回归（GI-c14359 / GI-98695d）。

读法：GI-20261216-230557-c14359（assert_reusable_identity 未接线、None revision 当一致）；
GI-20261216-233711-98695d（resume_run 后旧 owner/lease 未清，新 worker 被挡最长 300 秒）。
"""
from __future__ import annotations

import pytest

from core.book_run import BookRunStore
from core.book_run_errors import BookRunConflictError, BookRunError, BookRunLeaseError


def _create_run(store: BookRunStore, *, run_id: str = "run-a", task_id: str = "t1",
                start: int = 1, end: int = 5, total: int = 5, plan_revision=None):
    return store.create(
        run_id=run_id, task_id=task_id,
        start_chapter=start, end_chapter=end, total_chapters=total,
        plan_revision=plan_revision,
    )


def _target(start: int = 1, end: int = 5, total: int = 5) -> dict:
    return {"start": start, "end": end, "total_chapters": total}


# ---------- GI-c14359: assert_reusable_identity ----------

def test_reuse_rejected_when_revision_changed(tmp_path):
    store = BookRunStore(tmp_path)
    _create_run(store, plan_revision=1)
    with pytest.raises(BookRunConflictError):
        store.assert_reusable_identity(
            "run-a", task_id="t1", project_dir=tmp_path,
            target=_target(), plan_revision=2,
        )


def test_reuse_allowed_when_revision_matches(tmp_path):
    store = BookRunStore(tmp_path)
    _create_run(store, plan_revision=2)
    run = store.assert_reusable_identity(
        "run-a", task_id="t1", project_dir=tmp_path,
        target=_target(), plan_revision=2,
    )
    assert run["run_id"] == "run-a"


def test_reuse_rejected_when_run_revision_missing(tmp_path):
    """旧 run revision=None + 计划 revision=2：None 不能当一致（EV2）。"""
    store = BookRunStore(tmp_path)
    _create_run(store, plan_revision=None)
    with pytest.raises(BookRunConflictError):
        store.assert_reusable_identity(
            "run-a", task_id="t1", project_dir=tmp_path,
            target=_target(), plan_revision=2,
        )


def test_reuse_rejected_when_plan_revision_missing(tmp_path):
    store = BookRunStore(tmp_path)
    _create_run(store, plan_revision=1)
    with pytest.raises(BookRunConflictError):
        store.assert_reusable_identity(
            "run-a", task_id="t1", project_dir=tmp_path,
            target=_target(), plan_revision=None,
        )


def test_reuse_allowed_when_both_revisions_absent(tmp_path):
    store = BookRunStore(tmp_path)
    _create_run(store, plan_revision=None)
    run = store.assert_reusable_identity(
        "run-a", task_id="t1", project_dir=tmp_path,
        target=_target(), plan_revision=None,
    )
    assert run["run_id"] == "run-a"


def test_reuse_rejected_when_target_changed(tmp_path):
    store = BookRunStore(tmp_path)
    _create_run(store, end=5, total=5, plan_revision=1)
    with pytest.raises(BookRunConflictError):
        store.assert_reusable_identity(
            "run-a", task_id="t1", project_dir=tmp_path,
            target=_target(end=10, total=10), plan_revision=1,
        )


def test_gcb_run_book_run_refuses_conflicting_reuse(tmp_path):
    """_gcb_run_book_run 复用旧 run 前必须做身份校验；冲突禁止 run 并提示新建/显式废弃。"""
    from core.ai_controller_helpers import AIControllerHelperMixin

    store = BookRunStore(tmp_path)
    _create_run(store, run_id="task_t1_1-5", task_id="t1", plan_revision=1)
    ctrl = object.__new__(AIControllerHelperMixin)
    task_plan = {"task_id": "t1", "book_run_id": "task:t1:1-5", "plan_revision": 2}
    result = ctrl._gcb_run_book_run(task_plan, str(tmp_path), 1, 5, 5)
    assert result.get("status") in {"conflict", "error"}
    explanation = str(result.get("explanation") or "")
    assert "新建" in explanation or "废弃" in explanation
    run = store.get("task_t1_1-5")
    assert (run.get("chapters") or {}) == {}  # 冲突时不得推进任何章节


def test_completed_run_identity_ok_but_execution_refused(tmp_path):
    """旧 run completed 后重跑：身份一致可通过校验，但不得静默继续执行。"""
    store = BookRunStore(tmp_path)
    _create_run(store, plan_revision=1)

    def _complete(run):
        run["status"] = "completed"
        run.setdefault("finalization", {})["status"] = "done"
        run["finalization"]["replay_required"] = False

    store.update("run-a", expected_version=int(store.get("run-a")["version"]), mutator=_complete)
    run = store.assert_reusable_identity(
        "run-a", task_id="t1", project_dir=tmp_path,
        target=_target(), plan_revision=1,
    )
    assert run["status"] == "completed"
    with pytest.raises(BookRunError):
        store.claim("run-a", owner="new-worker", lease_seconds=300)


# ---------- GI-98695d: resume_run 租约清理 ----------

def _stopped_run(store: BookRunStore, *, lease_seconds: int = 300, run_id: str = "run-b"):
    _create_run(store, run_id=run_id)
    store.claim(run_id, owner="old-worker", lease_seconds=lease_seconds)
    store.request_stop(run_id, reason="user_request")
    return store.get(run_id)


def test_resume_clears_lease_and_allows_immediate_new_claim(tmp_path):
    store = BookRunStore(tmp_path)
    stopped = _stopped_run(store)
    resumed = store.resume_run("run-b", expected_version=int(stopped["version"]))
    assert resumed["status"] == "running"
    assert not resumed.get("owner")  # 旧 owner 必须清除
    assert not resumed.get("lease_expires_at")  # 旧租约必须失效
    claimed = store.claim("run-b", owner="new-worker", lease_seconds=300)  # 不等待 300 秒
    assert claimed["owner"] == "new-worker"


def test_resume_fences_old_worker_token(tmp_path):
    store = BookRunStore(tmp_path)
    stopped = _stopped_run(store)
    old_token = int(stopped.get("fencing_token", 0))
    store.resume_run("run-b", expected_version=int(stopped["version"]))
    current = store.get("run-b")
    assert int(current.get("fencing_token", 0)) > old_token  # 旧 worker 仍存活也立即失效
    with pytest.raises(BookRunLeaseError):
        store.update(
            "run-b", expected_version=int(current["version"]),
            mutator=lambda run: None,
            owner="old-worker", fencing_token=old_token,
        )


def test_resume_when_lease_already_expired(tmp_path):
    store = BookRunStore(tmp_path)
    stopped = _stopped_run(store, lease_seconds=0)
    resumed = store.resume_run("run-b", expected_version=int(stopped["version"]))
    assert resumed["status"] == "running"
    claimed = store.claim("run-b", owner="new-worker", lease_seconds=300)
    assert claimed["owner"] == "new-worker"


def test_resume_twice_rejected(tmp_path):
    store = BookRunStore(tmp_path)
    stopped = _stopped_run(store)
    resumed = store.resume_run("run-b", expected_version=int(stopped["version"]))
    with pytest.raises(BookRunConflictError):
        store.resume_run("run-b", expected_version=int(resumed["version"]))


def test_resume_expected_version_conflict(tmp_path):
    store = BookRunStore(tmp_path)
    stopped = _stopped_run(store)
    with pytest.raises(BookRunConflictError):
        store.resume_run("run-b", expected_version=int(stopped["version"]) + 999)


# ---------- GI-20261218-155848-ba4e79: legacy revision 键必须参与复用身份校验 ----------

def test_plan_revision_falls_back_to_legacy_keys():
    from core.book_run_reuse_guard import _plan_revision

    assert _plan_revision({"plan_revision": 1, "revision": 2}) == 1  # 主键优先
    assert _plan_revision({"revision": 2}) == 2
    assert _plan_revision({"_plan_manifest_revision": 3}) == 3
    assert _plan_revision({}) is None


def test_reuse_rejected_when_legacy_revision_changed(tmp_path):
    """计划只带 legacy `revision` 键时也必须参与比对：run 无修订号 + 计划有修订号 = 冲突（GI-155848）。"""
    from core.book_run_reuse_guard import _reusable_or_conflict

    store = BookRunStore(tmp_path)
    _create_run(store, plan_revision=None)
    result = _reusable_or_conflict(
        store, store.get("run-a"), {"task_id": "t1", "revision": 1}, str(tmp_path), 1, 5, 5,
    )
    assert result is not None
    assert result.get("status") == "conflict"


def test_reuse_allowed_when_legacy_revision_matches(tmp_path):
    from core.book_run_reuse_guard import _reusable_or_conflict

    store = BookRunStore(tmp_path)
    _create_run(store, plan_revision=2)
    result = _reusable_or_conflict(
        store, store.get("run-a"), {"task_id": "t1", "revision": 2}, str(tmp_path), 1, 5, 5,
    )
    assert result is None
