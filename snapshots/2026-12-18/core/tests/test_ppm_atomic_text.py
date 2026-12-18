"""Task 2 红测 B：_atomic_write_text 文本原子写。"""
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from project_persistence_manager import ProjectPersistenceManager


def test_atomic_write_text_creates_file():
    tmp = tempfile.mkdtemp()
    try:
        ppm = ProjectPersistenceManager(tmp)
        target = os.path.join(tmp, "test.txt")
        ok = ppm._atomic_write_text(target, "hello 前情")
        assert ok
        with open(target, encoding="utf-8") as f:
            assert f.read() == "hello 前情"
        # 无 .tmp 残留
        assert not os.path.exists(target + ".tmp")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_atomic_write_text_failure_preserves_old():
    """写入中 os.replace 抛错 → 旧文件内容不受损。"""
    tmp = tempfile.mkdtemp()
    try:
        ppm = ProjectPersistenceManager(tmp)
        target = os.path.join(tmp, "recap.txt")
        old_content = "旧前情内容"
        with open(target, "w", encoding="utf-8") as f:
            f.write(old_content)

        # mock os.replace 抛错

        def fake_replace(src, dst):
            msg = "disk full"
            raise OSError(msg)

        with patch("os.replace", side_effect=fake_replace):
            ok = ppm._atomic_write_text(target, "新前情内容")
        assert not ok

        with open(target, encoding="utf-8") as f:
            assert f.read() == old_content
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
