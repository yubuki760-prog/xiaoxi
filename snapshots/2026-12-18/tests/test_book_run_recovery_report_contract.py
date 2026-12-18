"""BookRun 收尾重放、畸形运行拒绝与报告分类契约。"""

from __future__ import annotations

import json

import pytest

from core.book_run import BookRunRunner, BookRunStorageError
from tests.test_book_run import FakeAdapter, make_store, start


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


@pytest.mark.parametrize("mutation", [
    {"current_chapter": "abc"},
    {"target": []},
    {"target": {"start": 5, "end": 2, "total_chapters": 10}},
    {"current_chapter": 99, "target": {"start": 1, "end": 3, "total_chapters": 3}},
    {"chapters": []},
    {"finalization": []},
    {"recovery": []},
    {"version": "abc"},
    {"status": {"bad": 1}},
])
def test_malformed_executable_run_rejected_before_generation(tmp_path, mutation):
    store = make_store(tmp_path)
    start(store, run_id="run-1")
    path = store.run_path("run-1")
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload.update(mutation)
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(BookRunStorageError, match="结构无效"):
        store.get("run-1")
    adapter = FakeAdapter()
    with pytest.raises(BookRunStorageError, match="结构无效"):
        BookRunRunner(store, adapter, lease_seconds=0).run("run-1")
    assert adapter.calls == []
    assert json.loads(path.read_text(encoding="utf-8")) == payload


def test_minimal_historical_run_summary_remains_readable(tmp_path):
    store = make_store(tmp_path)
    path = store.run_path("run-old")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({
        "run_id": "run-old", "task_id": "task-a", "status": "blocked",
        "updated_at": "2026-12-15T10:00:00+00:00",
    }), encoding="utf-8")
    assert store.get("run-old")["status"] == "blocked"
    with pytest.raises(BookRunStorageError, match="缺少可执行结构"):
        store.get_executable("run-old")


def test_missing_target_total_rejected_only_at_execution(tmp_path):
    store = make_store(tmp_path)
    start(store, run_id="run-1")
    path = store.run_path("run-1")
    payload = json.loads(path.read_text(encoding="utf-8"))
    payload["target"].pop("total_chapters")
    path.write_text(json.dumps(payload), encoding="utf-8")

    assert store.get("run-1")["target"]["end"] == 3
    with pytest.raises(BookRunStorageError, match=r"target\.total_chapters 缺失"):
        store.get_executable("run-1")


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
