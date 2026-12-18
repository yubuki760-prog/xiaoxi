"""P356: 项目持久化坏结构隔离、参数校验与 dirty 补偿可靠性。"""
from __future__ import annotations

import json
import threading
from pathlib import Path

import pytest

from core.project_persistence_manager import ProjectPersistenceManager


def _ppm(tmp_path: Path) -> ProjectPersistenceManager:
    return ProjectPersistenceManager(tmp_path)


def _write(path: Path, value) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")


def test_load_project_state_and_meta_reject_non_object(tmp_path):
    ppm = _ppm(tmp_path)
    _write(Path(ppm.layout.project_state_path), ["bad"])
    assert ppm.load_project_state() is None
    _write(Path(ppm.layout.project_state_path), {"current_chapter": 3})
    assert ppm.load_project_state()["current_chapter"] == 3

    _write(ppm._project_meta_path(), ["bad-meta"])
    assert ppm.load_project_meta() is None
    _write(ppm._project_meta_path(), {"name": "正常"})
    assert ppm.load_project_meta()["name"] == "正常"


def test_load_task_plan_filters_bad_rows_and_handles_bad_envelope(tmp_path):
    ppm = _ppm(tmp_path)
    path = ppm._task_plan_path()
    _write(path, {"tasks": [{"id": "ok", "chapter_num": 1}, None, 7, "bad", []]})
    assert ppm.load_task_plan() == [{"id": "ok", "chapter_num": 1}]

    _write(path, {"tasks": "not-a-list"})
    assert ppm.load_task_plan() == []
    _write(path, [None, {"id": "legacy"}, 3])
    assert ppm.load_task_plan() == [{"id": "legacy"}]


def test_save_methods_reject_non_mapping_without_writing(tmp_path):
    ppm = _ppm(tmp_path)
    assert ppm.save_project_state(["bad"]) is False
    assert ppm.save_project_meta(None) is False
    assert ppm.save_task_plan({"not": "list"}) is False
    assert ppm.save_chapter_record(1, ["bad"]) is False
    assert ppm.save_chapter_quality_report(1, None) is False
    assert not Path(ppm.layout.project_state_path).exists()
    assert not Path(ppm.layout.chapter_json_path(1)).exists()


def test_chapter_num_must_be_positive_integer(tmp_path):
    ppm = _ppm(tmp_path)
    for bad in (0, -1, 1.5, "3", True):
        assert ppm.save_chapter_record(bad, {"x": 1}) is False
        assert ppm.save_chapter_quality_report(bad, {"score": 90}) is False
    assert not list((tmp_path / "02_章节").rglob("chapter_*.json")) if (tmp_path / "02_章节").exists() else True


def test_update_task_plan_bad_rows_do_not_crash_and_valid_row_updates(tmp_path):
    ppm = _ppm(tmp_path)
    _write(ppm._task_plan_path(), {"tasks": [None, 4, {"chapter_num": 2, "status": "planned"}]})
    assert ppm.update_task_plan(2, status="done") is True
    tasks = ppm.load_task_plan()
    assert len(tasks) == 1 and tasks[0]["status"] == "done"
    assert ppm.update_task_plan("bad", status="x") is False


def test_mark_dirty_rejects_bad_compensation_and_preserves_existing(tmp_path):
    ppm = _ppm(tmp_path)
    assert ppm.mark_state_dirty(None) is False
    assert ppm.mark_state_dirty(["bad"]) is False
    assert ppm.mark_state_dirty({"op": "", "payload": {}}) is False
    assert ppm.mark_state_dirty({"op": "ok", "payload": {"n": 1}}) is True
    assert ppm.mark_state_dirty({"op": "ok2", "payload": {"n": 2}}) is True
    data = json.loads(ppm._dirty_path().read_text(encoding="utf-8"))
    assert [op["op"] for op in data["ops"]] == ["ok", "ok2"]


def test_replay_skips_malformed_rows_but_keeps_unknown_for_manual_work(tmp_path):
    ppm = _ppm(tmp_path)
    path = ppm._dirty_path()
    _write(path, {"ops": [None, 7, "bad", {"payload": {}}, {"op": "known", "payload": {"v": 1}}, {"op": "unknown"}]})
    seen = []
    assert ppm.replay_dirty_state({"known": lambda payload: seen.append(payload) or True}) is False
    assert seen == [{"v": 1}]
    remaining = json.loads(path.read_text(encoding="utf-8"))["ops"]
    assert [op.get("op") for op in remaining] == [None, None, None, None, "unknown"]


def test_replay_handler_exception_keeps_operation_and_continues(tmp_path):
    ppm = _ppm(tmp_path)
    path = ppm._dirty_path()
    _write(path, {"ops": [
        {"op": "boom", "payload": {}},
        {"op": "good", "payload": {}},
    ]})

    def boom(_payload):
        raise RuntimeError("handler failed")

    assert ppm.replay_dirty_state({"boom": boom, "good": lambda _p: True}) is False
    remaining = json.loads(path.read_text(encoding="utf-8"))["ops"]
    assert [op["op"] for op in remaining] == ["boom"]


def test_mark_does_not_overwrite_corrupt_dirty_log(tmp_path):
    ppm = _ppm(tmp_path)
    path = ppm._dirty_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{broken-json", encoding="utf-8")
    assert ppm.mark_state_dirty({"op": "new", "payload": {}}) is False
    assert path.read_text(encoding="utf-8") == "{broken-json"


def test_concurrent_mark_dirty_does_not_lose_operations(tmp_path):
    ppm = _ppm(tmp_path)
    barrier = threading.Barrier(8)

    def worker(index: int) -> None:
        barrier.wait()
        assert ppm.mark_state_dirty({"op": f"op{index}", "payload": {"i": index}}) is True

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)
        assert not thread.is_alive()

    data = json.loads(ppm._dirty_path().read_text(encoding="utf-8"))
    assert len(data["ops"]) == 8
    assert {op["payload"]["i"] for op in data["ops"]} == set(range(8))
