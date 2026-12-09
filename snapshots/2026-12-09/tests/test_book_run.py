"""BookRun 无人值守调度契约：持久化、崩溃接管、质量降级与失败收尾。"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.book_run import (
    BookRunConflictError,
    BookRunLeaseError,
    BookRunNotFoundError,
    BookRunRunner,
    BookRunStorageError,
    BookRunStore,
)


class SimulatedKill(BaseException):
    """模拟进程被直接杀死：不执行 finally，也不写终态。"""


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
        outcome = self.outcomes.get(chapter, {"outcome": "formal", "score": 80})
        return dict(outcome)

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

    with pytest.raises(Exception):
        store.update("run-1", expected_version=run["version"] - 1, mutator=lambda r: r)


def test_stale_fencing_token_cannot_write(tmp_path):
    store = make_store(tmp_path)
    run = start(store, run_id="run-1")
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
        store.update(run["run_id"], expected_version=run["version"], mutator=lambda current: current.update(run))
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


def test_pending_finalization_replayed_once_after_restart(tmp_path):
    store = make_store(tmp_path)
    run = start(store, run_id="run-1", end_chapter=1, total_chapters=1)

    def finish(r):
        r["status"] = "blocked"
        r["current_chapter"] = 1
        r["finalization"]["status"] = "pending"

    store.update("run-1", expected_version=run["version"], mutator=finish)
    adapter = FakeAdapter()
    result = BookRunRunner(store, adapter, lease_seconds=0).run("run-1")
    assert result["status"] == "blocked"
    assert len(adapter.finalizations) == 1
    assert result["finalization"]["status"] == "done"


def test_corrupt_run_is_quarantined_and_not_silently_recreated(tmp_path):
    store = make_store(tmp_path)
    path = store.run_path("broken")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not-json", encoding="utf-8")
    with pytest.raises(BookRunStorageError):
        store.get("broken")
    assert list(path.parent.glob("*.quarantine.*"))


def test_report_distinguishes_all_delivery_classes(tmp_path):
    store = make_store(tmp_path)
    start(store, run_id="run-1", end_chapter=5, total_chapters=5)

    def seed(run):
        records = {
            "1": "tolerated", "2": "secondary_prose", "3": "secondary_outline",
            "4": "locally_modified",
        }
        for number, state in records.items():
            run["chapters"][number] = {
                "chapter": int(number), "state": state, "accepted": state in {"tolerated", "locally_modified"},
                "attempts": 1, "failure_history": [],
            }
        run["status"] = "blocked"
        run["current_chapter"] = 3
        run["finalization"]["status"] = "pending"

    run = store.get("run-1")
    store.update("run-1", expected_version=run["version"], mutator=seed)
    result = BookRunRunner(store, FakeAdapter(), lease_seconds=0).run("run-1")
    counts = result["counts"]
    assert counts["tolerated"] == 1
    assert counts["secondary_prose"] == 1
    assert counts["secondary_outline"] == 1
    assert counts["locally_modified"] == 1
    assert counts["not_started"] == 1
    report = json.loads(store.report_path("run-1").read_text(encoding="utf-8"))
    assert report["counts"] == counts
    assert "次级正文" in store.report_path("run-1").with_suffix(".md").read_text(encoding="utf-8")


def _package_adapter(tmp_path):
    from core.book_run_adapter import ActiveChainBookAdapter
    return ActiveChainBookAdapter(object(), {"title": "测试书"}, project_dir=tmp_path / "project")


def _package_report(adapter, states):
    from core.chapter_lifecycle import content_sha256
    chapters = {}
    for number, state in states.items():
        directory = Path(adapter.layout.chapter_dir(number))
        directory.mkdir(parents=True, exist_ok=True)
        record = {"state": state, "accepted": state not in {"failed", "missing", "secondary_prose", "secondary_outline"}}
        if state != "secondary_outline" and state != "missing":
            name = "失败候选.md" if state == "failed" else "正文.md"
            source = directory / name
            source.write_text(f"第{number}章正文", encoding="utf-8")
            record["filepath"] = str(source)
            if state not in {"failed", "secondary_prose"}:
                record["content_hash"] = content_sha256(source.read_text(encoding="utf-8-sig"))
        elif state == "secondary_outline":
            source = directory / "次级产出_章纲.json"
            source.write_text('{"beat": "章纲"}', encoding="utf-8")
            record["outline_path"] = str(source)
        chapters[str(number)] = record
    counts = {state: list(states.values()).count(state) for state in set(states.values())}
    return {"target": {"start": 1, "end": max(states)}, "counts": counts, "chapters": chapters}


def test_work_package_exports_all_classes_and_rejects_incomplete_formal(tmp_path):
    adapter = _package_adapter(tmp_path)
    states = {1: "passed", 2: "secondary_prose", 3: "secondary_outline", 4: "failed", 5: "missing"}
    result = adapter.export_work_package({"run_id": "classes", "task_id": "t"}, _package_report(adapter, states), [])
    root = Path(result["root"])
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert result["success"] is True and result["formal_complete"] is False
    assert manifest["complete"] is True  # 导出执行完整；书稿完整性只看 formal_complete。
    assert len(manifest["chapters"]) == 5
    assert (root / "01_正式与标注正文" / "第001章.md").is_file()
    assert (root / "02_S1次级正文_不入正式全本" / "第002章_次级产出.md").is_file()
    assert list((root / "03_S2次级章纲_不是正文").glob("第003章*"))
    assert list((root / "04_失败候选_未accepted").glob("第004章*"))
    assert (root / "05_缺失清单" / "第005章_缺失.json").is_file()
    assert manifest["s1_in_formal"] is False and manifest["s2_counted_as_prose"] is False


def test_work_package_labeled_and_missing_sources_are_visible(tmp_path):
    adapter = _package_adapter(tmp_path)
    report = _package_report(adapter, {1: "locally_modified"})
    result = adapter.export_work_package({"run_id": "labeled", "task_id": "t"}, report, [])
    assert result["success"] is True and result["formal_complete"] is False
    assert "未经新质量链验证" in (Path(result["root"]) / "01_正式与标注正文" / "第001章.md").read_text(encoding="utf-8")
    absent = tmp_path / "absent.md"
    report["chapters"]["1"]["filepath"] = str(absent)
    errors = []
    failed = adapter.export_work_package({"run_id": "missing", "task_id": "t"}, report, errors)
    assert failed["success"] is False and failed["formal_complete"] is False and errors
    assert any(item["chapter"] == 1 for item in failed["failed"])


def test_work_package_strict_and_labeled_manuscripts_are_separate(tmp_path):
    adapter = _package_adapter(tmp_path)
    states = {1: "passed", 2: "tolerated", 3: "locally_modified"}
    result = adapter.export_work_package({"run_id": "split", "task_id": "t"}, _package_report(adapter, states), [])
    root = Path(result["root"])
    strict = (root / "严格formal合订" / "测试书_合订.md").read_text(encoding="utf-8")
    labeled = (root / "带标注交付合订" / "测试书_合订.md").read_text(encoding="utf-8")
    assert "第1章正文" in strict and "第2章正文" not in strict and "第3章正文" not in strict
    assert all(f"第{n}章正文" in labeled for n in (1, 2, 3))
    assert "豁免" in labeled and "未经新质量" in labeled
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["formal_manuscript"] == "" and manifest["formal_export"]["exported"] == [1]
    assert manifest["delivery_status"] == "complete_with_labels"
    assert manifest["complete_with_labels"] is True
    assert Path(manifest["labeled_manuscript"]).parent.name == "带标注交付合订"


@pytest.mark.parametrize("state", ["passed", "accepted_ai", "accepted_user"])
def test_work_package_all_formal_states_promote_formal_manuscript(tmp_path, state):
    adapter = _package_adapter(tmp_path)
    report = _package_report(adapter, {1: state})
    report["counts"].update(secondary_prose=0, secondary_outline=0)
    result = adapter.export_work_package({"run_id": f"formal-{state}", "task_id": "t"}, report, [])
    assert result["formal_complete"] is True and result["complete"] is True
    assert result["delivery_status"] == "formal_complete"
    assert result["complete_with_labels"] is False
    assert Path(result["formal_manuscript"]).parent.name == "严格formal合订"
    assert result["formal_export"]["missing"] == [] and result["formal_export"]["failed"] == []

