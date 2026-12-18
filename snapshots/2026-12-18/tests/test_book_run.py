"""BookRun 无人值守调度契约：持久化、崩溃接管、质量降级与失败收尾。"""

from __future__ import annotations

import hashlib
import json

import pytest

from core.book_run import (
    BookRunConflictError,
    BookRunLeaseError,
    BookRunNotFoundError,
    BookRunRunner,
    BookRunStore,
)


class SimulatedKill(BaseException):
    """模拟进程被直接杀死：不执行 finally，也不写终态。"""


def write_formal_evidence(project_dir, chapter):
    """为调度桩生成与真实 CAS 提交等价的正文和 accepted state。"""
    from pathlib import Path

    content = f"第{chapter}章 调度测试正文，用于验证真实交付凭证。\n" * 3
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    chapter_dir = Path(project_dir) / "02_章节" / f"第{chapter:03d}章"
    body = chapter_dir / "正文.md"
    body.parent.mkdir(parents=True, exist_ok=True)
    body.write_text(content, encoding="utf-8")
    state_dir = chapter_dir / "system"
    state_dir.mkdir(exist_ok=True)
    (state_dir / "state.json").write_text(json.dumps({
        "schema_version": 1, "chapter_num": chapter,
        "accepted_hash": digest, "current_content_sha256": digest,
        "projection_hash": digest, "source_status": "accepted_ai",
        "projection_status": "current", "version": 2,
    }, ensure_ascii=False), encoding="utf-8")
    return digest


class FakeAdapter:
    def __init__(self, outcomes=None, kill_after=None, independent=False, finalize_error=None, kill_dependency=None):
        self.outcomes = dict(outcomes or {})
        self.kill_after = set(kill_after or ())
        self.kill_dependency = set(kill_dependency or ())
        self.calls = []
        self.s1_calls = []
        self.s2_calls = []
        self.diagnoses = []
        self.finalizations = []
        self.questions = []
        self.independent = independent
        self.finalize_error = finalize_error

    def generate_chapter(self, run, chapter):
        self.calls.append(chapter)
        if chapter in self.kill_after:
            self.kill_after.remove(chapter)
            raise SimulatedKill(chapter)
        outcome = dict(self.outcomes.get(chapter, {"outcome": "formal", "score": 80}))
        if BookRunRunner._formal_accepted(outcome):
            project_dir = (run.get("metadata") or {}).get("project_dir", "")
            if project_dir and outcome.get("state_source") != "legacy_no_state":
                outcome["content_hash"] = write_formal_evidence(project_dir, chapter)
        return outcome

    def produce_secondary_prose(self, run, chapter, failure):
        self.s1_calls.append(chapter)
        return dict(self.outcomes.get(("s1", chapter), {
            "outcome": "secondary_prose", "score": 55, "content_hash": f"s1-{chapter}",
        }))

    def produce_secondary_outline(self, run, chapter, failure):
        self.s2_calls.append(chapter)
        return dict(self.outcomes.get(("s2", chapter), {
            "outcome": "secondary_outline", "content_hash": f"s2-{chapter}",
        }))

    def can_continue_independently(self, run, chapter, outcome, next_chapter):
        if chapter in self.kill_dependency:
            self.kill_dependency.remove(chapter)
            raise SimulatedKill(chapter)
        return self.independent

    def diagnose_volume(self, run, reason):
        self.diagnoses.append(reason)
        return {"checked": True, "action": "safe_stop", "reason": reason}

    def finalize(self, run, report):
        self.finalizations.append(report["counts"])
        if self.finalize_error:
            raise self.finalize_error
        return {"audit": "checked", "export": "work_package", "report": "report.json"}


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


def test_create_persists_full_target_and_cas(tmp_path):
    store = make_store(tmp_path)
    run = start(store, run_id="run-1")
    assert run["target"] == {"start": 1, "end": 3, "total_chapters": 3}
    assert run["status"] == "running"
    assert run["plan_revision"] == 7
    assert run["auto_finalize"] is True
    assert store.get("run-1")["current_chapter"] == 1

    with pytest.raises(BookRunConflictError):
        store.update("run-1", expected_version=run["version"] - 1, mutator=lambda r: r)


def test_stale_fencing_token_cannot_write(tmp_path):
    store = make_store(tmp_path)
    start(store, run_id="run-1")
    first = store.claim("run-1", owner="old", lease_seconds=0)
    second = store.claim("run-1", owner="new", lease_seconds=60)
    assert second["fencing_token"] > first["fencing_token"]

    def change(r):
        r["current_chapter"] = 2

    with pytest.raises(BookRunLeaseError):
        store.update(
            "run-1", expected_version=second["version"], mutator=change,
            owner="old", fencing_token=first["fencing_token"],
        )


def test_two_process_kills_resume_remaining_and_finalize_without_input(tmp_path):
    store = make_store(tmp_path)
    start(store, run_id="run-1")
    adapter = FakeAdapter(kill_after={1, 2})

    for attempt in range(3):
        runner = BookRunRunner(store, adapter, owner=f"worker-{attempt + 1}", lease_seconds=0)
        if attempt < 2:
            with pytest.raises(SimulatedKill):
                runner.run("run-1")
        else:
            result = runner.run("run-1")
            assert result["status"] == "completed"

    assert adapter.calls == [1, 1, 2, 2, 3]
    assert adapter.questions == []
    assert len(adapter.finalizations) == 1
    assert store.get("run-1")["counts"]["formal"] == 3
    assert store.get("run-1")["finalization"]["status"] == "done"


def test_user_stop_is_not_auto_resumed(tmp_path):
    store = make_store(tmp_path)
    start(store, run_id="run-1")
    store.request_stop("run-1", reason="user")
    assert store.get("run-1")["status"] == "stopped_by_user"
    assert store.recoverable_runs() == []


def test_l0_failure_tries_valid_s1_and_keeps_it_out_of_formal(tmp_path):
    store = make_store(tmp_path)
    start(store, run_id="run-1", end_chapter=1, total_chapters=1)
    adapter = FakeAdapter(outcomes={1: {
        "outcome": "failed", "error_type": "l0_unresolved", "s1_eligible": True,
        "issues": ["timeline"],
    }})
    result = BookRunRunner(store, adapter).run("run-1")
    assert adapter.s1_calls == [1]
    assert result["counts"]["secondary_prose"] == 1
    assert result["counts"]["formal"] == 0
    record = result["chapters"]["1"]
    assert record["state"] == "secondary_prose"
    assert record["quality_status"] == "review_required"
    assert record["accepted"] is False
    assert result["delivery_status"] == "secondary_only"


def test_high_score_but_quality_failed_is_not_accepted(tmp_path):
    store = make_store(tmp_path)
    start(store, run_id="run-1", end_chapter=1, total_chapters=1)
    adapter = FakeAdapter(outcomes={1: {
        "success": True, "quality_passed": False, "final_score": 96,
        "quality_status": "degraded_warning", "content_hash": "candidate-high",
        "outcome": "formal", "disposition": "passed",
    }})
    result = BookRunRunner(store, adapter).run("run-1")
    assert result["counts"]["formal"] == 0
    assert result["counts"]["secondary_prose"] == 1
    assert result["chapters"]["1"]["accepted"] is False


def test_invalid_s1_becomes_s2_and_strong_dependency_stops_before_next_chapter(tmp_path):
    store = make_store(tmp_path)
    start(store, run_id="run-1")
    adapter = FakeAdapter(outcomes={
        1: {"outcome": "failed", "error_type": "l0_unresolved", "s1_eligible": True},
        ("s1", 1): {"outcome": "failed", "error_type": "l0_unresolved"},
    })
    result = BookRunRunner(store, adapter).run("run-1")
    assert adapter.s1_calls == [1]
    assert adapter.s2_calls == [1]
    assert adapter.calls == [1]
    assert len(adapter.diagnoses) == 1
    assert result["status"] == "blocked"
    assert result["counts"]["secondary_outline"] == 1
    assert result["counts"]["missing_prose"] == 1
    assert len(adapter.finalizations) == 1


def test_independent_missing_can_continue_but_two_consecutive_missing_trigger_diagnosis(tmp_path):
    store = make_store(tmp_path)
    start(store, run_id="run-1", end_chapter=4, total_chapters=4)
    adapter = FakeAdapter(independent=True, outcomes={
        1: {"outcome": "failed", "s1_eligible": False, "s2_eligible": True},
        2: {"outcome": "failed", "s1_eligible": False, "s2_eligible": True},
        3: {"outcome": "formal"},
        4: {"outcome": "formal"},
    })
    result = BookRunRunner(store, adapter).run("run-1")
    assert adapter.calls == [1, 2]
    assert len(adapter.diagnoses) >= 1
    assert result["status"] == "blocked"
    assert result["counts"]["secondary_outline"] == 2
    assert result["counts"]["not_started"] == 2


def test_kill_after_s2_before_dependency_decision_resumes_safely(tmp_path):
    store = make_store(tmp_path)
    start(store, run_id="run-1", end_chapter=3, total_chapters=3)
    adapter = FakeAdapter(outcomes={
        1: {"outcome": "failed", "s1_eligible": False, "s2_eligible": True},
    }, kill_dependency={1}, independent=False)
    runner = BookRunRunner(store, adapter, owner="first", lease_seconds=0)
    with pytest.raises(SimulatedKill):
        runner.run("run-1")
    assert store.get("run-1")["current_chapter"] == 1
    assert store.get("run-1")["chapters"]["1"]["dependency_decision"] == "pending"

    resumed = BookRunRunner(store, adapter, owner="second", lease_seconds=0).run("run-1")
    assert adapter.calls == [1]  # 不得重写已 S2 的第 1 章
    assert resumed["status"] == "blocked"
    assert adapter.s2_calls == [1]
    assert len(adapter.diagnoses) == 1


def _pending_s2_run(store, tmp_path, *, error_type="dependency_blocked", consecutive=1):
    run = start(store, run_id="run-s2")
    failure = {"error_type": error_type}
    run["chapters"]["1"] = {
        "state": "secondary_outline", "source_status": "secondary_outline",
        "accepted": False, "prose_status": "missing", "dependency_decision": "pending",
        "failure_history": [failure],
    }
    run["degradation"]["consecutive_missing"] = consecutive
    return store.update(
        run["run_id"], expected_version=run["version"],
        mutator=lambda current: current.update(run),
    )


def test_user_s2_independent_decision_persists_without_accepting_outline(tmp_path):
    store = make_store(tmp_path)
    _pending_s2_run(store, tmp_path)
    decided = store.decide_dependency(
        "run-s2", 1, decision="independent", actor="user", confirmed=True,
    )
    record = decided["chapters"]["1"]
    assert record["dependency_decision"] == "independent"
    assert record["decision_source"] == "user"
    assert record["accepted"] is False
    assert record["prose_status"] != "accepted"


def test_user_s2_hard_block_and_consecutive_limit_cannot_be_overridden(tmp_path):
    store = make_store(tmp_path)
    _pending_s2_run(store, tmp_path, error_type="provider_unavailable")
    with pytest.raises(BookRunConflictError, match="provider"):
        store.decide_dependency("run-s2", 1, decision="independent", confirmed=True)

    second_root = tmp_path / "second"
    store = make_store(second_root)
    _pending_s2_run(store, second_root, consecutive=2)
    with pytest.raises(BookRunConflictError, match="连续缺失"):
        store.decide_dependency("run-s2", 1, decision="independent", confirmed=True)


def test_user_s2_hold_requires_pending_and_rejects_duplicate_or_invalid_chapter(tmp_path):
    store = make_store(tmp_path)
    _pending_s2_run(store, tmp_path)
    held = store.decide_dependency("run-s2", 1, decision="hold", actor="user")
    assert held["chapters"]["1"]["dependency_decision"] == "blocked"
    with pytest.raises(BookRunConflictError):
        store.decide_dependency("run-s2", 1, decision="independent", confirmed=True)
    with pytest.raises(BookRunNotFoundError):
        store.decide_dependency("run-s2", 9, decision="hold")


def test_existing_s2_hold_stays_blocked_but_independent_advances(tmp_path):
    for decision, expected_calls in (
        ("blocked", []),
        ("independent", [2, 3]),
    ):
        root = tmp_path / decision
        store = make_store(root)
        run = start(store, run_id="run-s2")
        run["chapters"]["1"] = {
            "state": "secondary_outline", "source_status": "secondary_outline",
            "accepted": False, "prose_status": "missing",
            "dependency_decision": decision,
            "failure_history": [{"error_type": "dependency_blocked"}],
        }
        run["degradation"]["consecutive_missing"] = 0
        store.update(run["run_id"], expected_version=run["version"], mutator=lambda current, latest=run: current.update(latest))
        adapter = FakeAdapter()
        result = BookRunRunner(store, adapter, owner=f"owner-{decision}", lease_seconds=0).run("run-s2")
        assert result["status"] == "blocked"  # S2 章纲仍缺正式正文，不能显示完成
        assert adapter.calls == expected_calls


def test_finalizer_failure_is_visible_and_terminal_report_still_saved(tmp_path):
    store = make_store(tmp_path)
    start(store, run_id="run-1", end_chapter=1, total_chapters=1)
    adapter = FakeAdapter(finalize_error=RuntimeError("disk full"))
    result = BookRunRunner(store, adapter).run("run-1")
    assert result["status"] == "completed"
    assert result["finalization"]["status"] == "failed"
    assert "disk full" in result["finalization"]["errors"][0]
    assert store.report_path("run-1").exists()

