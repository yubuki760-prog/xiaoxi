"""BookRun 正文缺失/变更、旧工程 CAS 与最终交付复检。"""

from __future__ import annotations

from core.book_run import BookRunRunner, BookRunStore
from tests.test_book_run_acceptance_evidence import (
    _Adapter,
    _digest,
    _run,
    _write_accepted_state,
)


def test_missing_body_with_matching_state_is_rejected(tmp_path):
    project = tmp_path / "project"
    content = "第1章 完整正文，至少十个字。"
    content_hash = _write_accepted_state(project, 1, content)
    (project / "02_章节/第001章/正文.md").unlink()

    result, run = _run(tmp_path, {
        "outcome": "formal", "success": True, "accepted": True,
        "content_hash": content_hash, "score": 80,
    })

    record = run["chapters"]["1"]
    assert record["state"] != "passed"
    assert record["accepted"] is False
    assert result["counts"]["formal"] == 0
    assert result["delivery_status"] != "formal_complete"


def test_changed_body_with_matching_state_is_rejected(tmp_path):
    project = tmp_path / "project"
    content_hash = _write_accepted_state(project, 1, "第1章 原始正文，至少十个字。")
    body = project / "02_章节/第001章/正文.md"
    body.write_text("第1章 被替换的正文，内容完全不同。", encoding="utf-8")

    result, run = _run(tmp_path, {
        "outcome": "formal", "success": True, "accepted": True,
        "content_hash": content_hash, "score": 80,
    })

    assert run["chapters"]["1"]["accepted"] is False
    assert result["counts"]["formal"] == 0
    assert result["delivery_status"] != "formal_complete"


def test_legacy_cas_skipped_requires_matching_body(tmp_path):
    project = tmp_path / "project"
    content = "第1章 旧工程正文，至少十个字。"
    body = project / "02_章节/第001章/正文.md"
    body.parent.mkdir(parents=True)
    body.write_text(content, encoding="utf-8")

    result, run = _run(tmp_path, {
        "outcome": "formal", "success": True, "accepted": True,
        "content_hash": _digest(content), "cas_skipped": True,
        "state_source": "legacy_no_state", "score": 80,
    })

    assert run["chapters"]["1"]["state"] == "passed"
    assert result["counts"]["formal"] == 1
    assert result["delivery_status"] == "formal_complete"


def test_cas_skipped_without_body_is_rejected(tmp_path):
    result, run = _run(tmp_path, {
        "outcome": "formal", "success": True, "accepted": True,
        "content_hash": "a" * 64, "cas_skipped": True,
        "state_source": "legacy_no_state", "score": 80,
    })

    assert run["chapters"]["1"]["accepted"] is False
    assert result["counts"]["formal"] == 0
    assert result["delivery_status"] != "formal_complete"


def test_final_delivery_rechecks_body_after_generation(tmp_path):
    project = tmp_path / "project"
    content = "第1章 完整正文，至少十个字。"
    content_hash = _write_accepted_state(project, 1, content)

    class _DeletingAdapter(_Adapter):
        def generate_chapter(self, run, chapter):
            outcome = super().generate_chapter(run, chapter)
            (project / "02_章节/第001章/正文.md").unlink()
            return outcome

    store = BookRunStore(project)
    store.create(task_id="task-evidence", start_chapter=1, end_chapter=1,
                 total_chapters=1, run_id="run-evidence")
    outcome = {"outcome": "formal", "success": True, "accepted": True,
               "content_hash": content_hash, "score": 80}
    result = BookRunRunner(store, _DeletingAdapter(outcome), owner="evidence",
                           lease_seconds=0).run("run-evidence")

    assert result["status"] == "blocked"
    assert result["counts"]["formal"] == 0
    assert result["delivery_status"] == "incomplete_work_package"
    assert store.get("run-evidence")["chapters"]["1"]["state"] == "failed"


def test_target_finish_rechecks_persisted_record_after_body_loss(tmp_path):
    project = tmp_path / "project"
    content = "第1章 完整正文，至少十个字。"
    content_hash = _write_accepted_state(project, 1, content)
    store = BookRunStore(project)
    run = store.create(
        task_id="task-evidence", start_chapter=1, end_chapter=1,
        total_chapters=1, run_id="run-evidence",
        metadata={"project_dir": str(project)},
    )

    def seed(current):
        current["current_chapter"] = 2
        current["chapters"] = {"1": {
            "chapter": 1, "state": "passed", "accepted": True,
            "content_hash": content_hash, "source_status": "accepted_ai",
        }}

    store.update(run["run_id"], expected_version=run["version"], mutator=seed)
    (project / "02_章节/第001章/正文.md").unlink()

    class _NoRegenerateAdapter(_Adapter):
        def generate_chapter(self, run, chapter):
            raise AssertionError("终态复核发现正文丢失后应先阻塞，不应直接重写")

    outcome = {"outcome": "formal", "content_hash": content_hash}
    result = BookRunRunner(
        store, _NoRegenerateAdapter(outcome), owner="evidence", lease_seconds=0,
    ).run("run-evidence")

    latest = store.get("run-evidence")
    assert result["status"] == "blocked"
    assert result["stop_reason"] == "acceptance_evidence_invalid"
    assert result["counts"]["formal"] == 0
    assert latest["current_chapter"] == 1
    assert latest["chapters"]["1"]["state"] == "missing"
    assert latest["chapters"]["1"]["accepted"] is False
    assert latest["chapters"]["1"]["evidence_error"]["error_type"] == "acceptance_body_missing"


def test_integrity_failure_cannot_be_skipped_as_independent_dependency(tmp_path):
    from core.book_run_recovery_support import hard_blocked_failed_record

    record = {
        "state": "failed", "dependency_decision": "independent",
        "error_type": "acceptance_body_missing",
        "failure_history": [{"error_type": "acceptance_body_missing"}],
    }

    assert hard_blocked_failed_record(record) == "acceptance_body_missing"


def test_real_adapter_requires_authoritative_state(tmp_path):
    from core.book_run_adapter import ActiveChainBookAdapter

    store = BookRunStore(tmp_path / "project")
    run = store.create(
        task_id="task-real", start_chapter=1, end_chapter=1,
        total_chapters=1, run_id="run-real",
    )
    adapter = ActiveChainBookAdapter(object(), {}, project_dir=tmp_path / "project")
    runner = BookRunRunner(store, adapter)
    outcome = {
        "outcome": "formal", "accepted": True, "success": True,
        "content_hash": "a" * 64,
    }

    error = runner._acceptance_evidence_error(run, 1, outcome)

    assert error is not None
    assert error["error_type"] == "acceptance_state_missing"
