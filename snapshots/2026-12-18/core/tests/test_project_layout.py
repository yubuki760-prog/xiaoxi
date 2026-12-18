"""Task 1 红相测试：ProjectLayout 路径权威 + ensure_base_tree。"""
import inspect
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from project_layout import ProjectLayout


def test_layout_paths():
    layout = ProjectLayout("X:/proj")
    assert layout.system_dir.endswith("system")
    assert layout.task_plan_path == os.path.join("X:/proj", "task_plan.json")
    assert layout.outline_dir == os.path.join("X:/proj", "01_大纲")
    assert layout.foreshadow_path == os.path.join("X:/proj", "system", "foreshadow_tracker.json")
    assert layout.volume_outline_path(3) == os.path.join("X:/proj", "01_大纲", "volume_03_outline.json")
    assert layout.volume_mirror_path(3) == os.path.join("X:/proj", "01_大纲", "卷纲_03.md")
    assert layout.volume_summary_path(3) == os.path.join("X:/proj", "05_笔记", "卷总结_03.md")
    assert layout.chapter_dir(7) == os.path.join("X:/proj", "02_章节", "第007章")
    # 只增不改/两层分离：章节旧版归档在 system/backups/章节归档/，不混入人读章节目录
    assert layout.archive_dir(123) == os.path.join("X:/proj", "system", "backups", "章节归档", "第123章")
    assert layout.archive_dir(7) != layout.chapter_dir(7), "归档目录不得与章节目录重合"


def test_ensure_base_tree():
    tmp = tempfile.mkdtemp()
    try:
        layout = ProjectLayout(tmp)
        layout.ensure_base_tree()
        for sub in ["01_大纲", "02_章节", "03_设定", "04_正文", "05_笔记",
                     "06_导出", "07_素材", "99_备份", "system"]:
            assert os.path.isdir(os.path.join(tmp, sub)), f"missing {sub}"
        assert os.path.isdir(os.path.join(tmp, "system", "reflections"))
        assert os.path.isdir(os.path.join(tmp, "system", "backups"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_no_old_path_literals():
    """源码护栏：禁旧路径字面量 outline/。"""
    src = inspect.getsource(__import__("project_layout"))
    assert "outline/" not in src, "源码中不应出现旧路径字面量 outline/"
