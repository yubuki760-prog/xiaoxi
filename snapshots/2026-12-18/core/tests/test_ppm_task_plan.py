"""Task 2 红测 A：task_plan 读写 + update（单门面 PPM）。"""
import inspect
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from project_persistence_manager import ProjectPersistenceManager


def _make_ppm(tmp):
    return ProjectPersistenceManager(tmp)


def test_save_and_load_task_plan():
    tmp = tempfile.mkdtemp()
    try:
        ppm = _make_ppm(tmp)
        tasks = [
            {"chapter_num": 1, "status": "completed", "title": "开篇"},
            {"chapter_num": 2, "status": "in_progress", "title": "启程"},
            {"chapter_num": 3, "status": "planned", "title": "偶遇"},
        ]
        ok = ppm.save_task_plan(tasks)
        assert ok, "save_task_plan 应返回 True"

        # 文件在 system/ 下（两层分离：程序状态层）
        tp_path = os.path.join(tmp, "system", "task_plan_state.json")
        assert os.path.isfile(tp_path), "task_plan_state.json 应在 system/ 下（两层分离）"

        loaded = ppm.load_task_plan()
        assert len(loaded) == 3
        assert loaded[1]["chapter_num"] == 2
        assert loaded[1]["status"] == "in_progress"

        # JSON 根带元信息
        import json
        with open(tp_path, encoding="utf-8") as f:
            raw = json.load(f)
        assert "_schema_version" in raw
        assert "_written_at" in raw
        assert "tasks" in raw
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_update_task_plan_marks_completed():
    tmp = tempfile.mkdtemp()
    try:
        ppm = _make_ppm(tmp)
        tasks = [
            {"chapter_num": 1, "status": "planned", "title": "开篇"},
            {"chapter_num": 2, "status": "planned", "title": "启程"},
            {"chapter_num": 5, "status": "planned", "title": "偶遇"},
        ]
        ppm.save_task_plan(tasks)

        ok = ppm.update_task_plan(5, status="completed")
        assert ok

        loaded = ppm.load_task_plan()
        target = next(t for t in loaded if t["chapter_num"] == 5)
        assert target["status"] == "completed"
        # 其他不变
        assert next(t for t in loaded if t["chapter_num"] == 1)["status"] == "planned"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_atomic_write_present():
    """源码护栏：PPM 内 os.replace 至少 2 处（_atomic_write + _atomic_write_text）。"""
    src = inspect.getsource(ProjectPersistenceManager)
    assert src.count("os.replace") >= 2, "应至少 2 处 os.replace（JSON + 文本原子写）"
