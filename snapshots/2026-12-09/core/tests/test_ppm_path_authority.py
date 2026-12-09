"""PPM 路径权威回归测试：所有方法应走 ProjectLayout。"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _make_ppm(tmp):
    from project_persistence_manager import ProjectPersistenceManager
    return ProjectPersistenceManager(tmp, log_callback=lambda *a, **k: None)


def test_task_plan_path_via_layout():
    """task_plan.json 路径应由 ProjectLayout 决定（PPM 不应硬编码）。
    
    验证：save_task_plan 写入的文件路径与 layout.task_plan_state_path 一致。
    """
    from project_layout import ProjectLayout
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout = ProjectLayout(tmp)
        ppm = _make_ppm(tmp)

        ok = ppm.save_task_plan([{"id": "t1", "status": "done"}])
        assert ok is True

        expected = layout.task_plan_state_path
        assert os.path.isfile(expected), \
            f"task_plan.json 应写入 layout 定义的路径: {expected}"
        # 不在工程根目录
        root_tp = os.path.join(tmp, "task_plan.json")
        assert not os.path.exists(root_tp) or os.path.abspath(root_tp) != os.path.abspath(expected), \
            "task_plan.json 不应硬编码在工程根"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_log_paths_via_layout():
    """generation_log / error_log / thermal_log 路径应由 ProjectLayout 决定。"""
    from project_layout import ProjectLayout
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout = ProjectLayout(tmp)
        ppm = _make_ppm(tmp)

        # 各写一条日志
        ppm.append_generation_log("test_phase", "test_action", {"chapter": 1})
        ppm.append_error_log("test_phase", "TestError", "测试错误")
        ppm.append_thermal_log("normal", 42.0, 50.0)

        assert os.path.isfile(layout.generation_log_path), \
            f"generation_log 应在 layout 路径: {layout.generation_log_path}"
        assert os.path.isfile(layout.error_log_path), \
            f"error_log 应在 layout 路径: {layout.error_log_path}"
        assert os.path.isfile(layout.thermal_log_path), \
            f"thermal_log 应在 layout 路径: {layout.thermal_log_path}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_state_dirty_path_via_layout():
    """state_dirty.json 路径应由 ProjectLayout 决定。"""
    from project_layout import ProjectLayout
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout = ProjectLayout(tmp)
        ppm = _make_ppm(tmp)

        ppm.mark_state_dirty({"op": "update_project_state", "payload": {"test": True}})

        assert os.path.isfile(layout.state_dirty_path), \
            f"state_dirty.json 应在 layout 路径: {layout.state_dirty_path}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_chapter_record_path_via_layout():
    """save_chapter_record 写入的 chapter_dir 应由 ProjectLayout 决定。"""
    from project_layout import ProjectLayout
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        layout = ProjectLayout(tmp)
        ppm = _make_ppm(tmp)

        ok = ppm.save_chapter_record(5, {"content": "测试", "summary": "摘要"})
        assert ok is True

        chap_dir = layout.chapter_dir(5)
        # layout.chapter_dir 可能返回字符串也可能返回 Path，统一判断
        chap_dir_str = str(chap_dir)
        assert os.path.isdir(chap_dir_str), \
            f"章节目录应在 layout 路径: {chap_dir_str}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_save_load_task_plan_roundtrip():
    """save_task_plan → load_task_plan 往返一致。"""
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)
        tasks = [
            {"id": "t1", "status": "done", "chapter_num": 1},
            {"id": "t2", "status": "doing", "chapter_num": 2},
        ]
        assert ppm.save_task_plan(tasks) is True

        loaded = ppm.load_task_plan()
        assert loaded is not None
        assert len(loaded) == 2
        assert loaded[0]["id"] == "t1"
        assert loaded[1]["status"] == "doing"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_mark_state_dirty_roundtrip():
    """mark_state_dirty → replay_dirty_state 往返一致。"""
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)
        ok = ppm.mark_state_dirty({"op": "update_project_state", "payload": {"current_chapter": 7}})
        assert ok is True

        # replay 需要传 handlers 字典
        result = {"called": False}
        def fake_handler(payload):
            result["called"] = True
            return True

        ok = ppm.replay_dirty_state({"update_project_state": fake_handler})
        assert ok is True
        assert result["called"] is True, "replay_dirty_state 应调用对应的 handler"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
