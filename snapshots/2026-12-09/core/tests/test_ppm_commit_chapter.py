"""Task 2 红测 C：commit_chapter_files 批量事务 + state_dirty 补偿。"""
import os
import shutil
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from project_persistence_manager import ProjectPersistenceManager


def _sample_files(tmp, n=5):
    files = []
    for i in range(n):
        p = os.path.join(tmp, f"file_{i}.txt")
        files.append((p, f"content_{i}"))
    return files


def test_commit_all_success():
    tmp = tempfile.mkdtemp()
    try:
        ppm = ProjectPersistenceManager(tmp)
        files = _sample_files(tmp, 5)
        ok = ppm.commit_chapter_files(files)
        assert ok
        for p, c in files:
            assert os.path.isfile(p), f"{p} 应存在"
            with open(p, encoding="utf-8") as f:
                assert f.read() == c
        # 无 .tmp 残留
        for p, _ in files:
            assert not os.path.exists(p + ".tmp"), f"{p}.tmp 应被清理"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_commit_failure_rollback():
    """第 4 个文件失败 → 前 3 个回滚、error_log 有记录、异常上抛。"""
    tmp = tempfile.mkdtemp()
    try:
        ppm = ProjectPersistenceManager(tmp)
        files = _sample_files(tmp, 5)

        original_replace = os.replace
        call_count = [0]

        def fake_replace(src, dst):
            call_count[0] += 1
            if call_count[0] == 4:
                msg = "boom on 4th"
                raise OSError(msg)
            return original_replace(src, dst)

        with patch("os.replace", side_effect=fake_replace):
            ok = ppm.commit_chapter_files(files)
        assert not ok

        # 所有目标文件应被回滚（要么从未 replace 成功，要么已回滚删除）
        existing = sum(1 for p, _ in files if os.path.isfile(p))
        assert existing == 0, f"失败后应无残留，但有 {existing} 个文件"

        # error_log 有记录
        err_path = os.path.join(tmp, "system", "error_log.jsonl")
        assert os.path.isfile(err_path), "error_log 应存在"
        with open(err_path, encoding="utf-8") as f:
            lines = [line for line in f.read().splitlines() if line.strip()]
        assert any("commit_chapter_files" in line or "boom on 4th" in line for line in lines)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_state_dirty_replay():
    tmp = tempfile.mkdtemp()
    try:
        ppm = ProjectPersistenceManager(tmp)
        # 先写 dirty
        ppm.mark_state_dirty({"op": "advance_beat", "payload": {"beat_id": "b1"}})

        dirty_path = os.path.join(tmp, "system", "state_dirty.json")
        assert os.path.isfile(dirty_path)

        replayed = []

        def handle_advance_beat(payload):
            replayed.append(("advance_beat", payload))
            return True

        handlers = {"advance_beat": handle_advance_beat}
        ok = ppm.replay_dirty_state(handlers)
        assert ok
        assert len(replayed) == 1
        assert replayed[0][1]["beat_id"] == "b1"
        # dirty 文件被删除
        assert not os.path.exists(dirty_path)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
