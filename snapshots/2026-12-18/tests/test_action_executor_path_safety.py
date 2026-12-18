"""基础创建文件动作不得借 filename 逃逸分类保存目录。"""

import os
from pathlib import Path

from core.action_executor import ActionExecutor


def _executor(tmp_path: Path) -> ActionExecutor:
    executor = ActionExecutor(log_callback=lambda *_args: None)
    for name, value in {
        "save_dir": tmp_path / "save",
        "novels_dir": tmp_path / "save" / "小说作品",
        "outlines_dir": tmp_path / "save" / "创作大纲",
        "research_dir": tmp_path / "save" / "研究资料",
    }.items():
        setattr(executor, name, value)
    return executor


def test_parent_traversal_is_rejected_before_write(tmp_path):
    outside = tmp_path / "outside.txt"
    result = _executor(tmp_path)._create_file("这是一段足够长的正文内容", f"..{os.sep}outside.txt")

    assert result["success"] is False
    assert "路径" in result["message"]
    assert not outside.exists()


def test_absolute_filename_is_rejected(tmp_path):
    outside = tmp_path / "absolute.txt"
    result = _executor(tmp_path)._create_file("这是一段足够长的正文内容", str(outside))

    assert result["success"] is False
    assert not outside.exists()


def test_absolute_path_inside_base_is_still_rejected(tmp_path):
    executor = _executor(tmp_path)
    inside = tmp_path / "save" / "小说作品" / "inside.txt"

    result = executor._create_file("这是一段足够长的小说正文", str(inside))

    assert result["success"] is False
    assert not inside.exists()


def test_normal_filename_still_saves_in_classified_directory(tmp_path):
    executor = _executor(tmp_path)
    result = executor._create_file("这是一段足够长的小说正文", "第001章.txt")

    assert result["success"] is True
    saved = Path(result["filepath"])
    assert saved.parent == Path(executor.novels_dir)
    assert saved.is_file()
