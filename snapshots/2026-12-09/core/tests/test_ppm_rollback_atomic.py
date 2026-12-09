"""D12 回归测试：commit_chapter_files 回滚应恢复旧版内容。"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _make_ppm(tmp):
    from project_persistence_manager import ProjectPersistenceManager
    return ProjectPersistenceManager(tmp, log_callback=lambda *a, **k: None)


def test_commit_rollback_restores_old_files():
    """重写场景：commit 中途失败，已 replace 的文件应恢复旧版内容，不应被删掉。
    
    场景：3 个文件，前 2 个 replace 成功，第 3 个失败 → 回滚。
    预期：前 2 个文件恢复为旧内容（不是被删掉）。
    """
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)
        chap_dir = os.path.join(tmp, "02_章节", "第001章")
        os.makedirs(chap_dir, exist_ok=True)

        # 预置 3 个旧文件
        f1 = os.path.join(chap_dir, "正文.md")
        f2 = os.path.join(chap_dir, "前情叙述.txt")
        f3 = os.path.join(chap_dir, "chapter_001.json")
        old_content_1 = "旧正文 v1"
        old_content_2 = "旧前情 v1"
        old_content_3 = '{"version": 1}'
        with open(f1, "w", encoding="utf-8") as f:
            f.write(old_content_1)
        with open(f2, "w", encoding="utf-8") as f:
            f.write(old_content_2)
        with open(f3, "w", encoding="utf-8") as f:
            f.write(old_content_3)

        # 构造 3 个文件的新内容，让第 3 个失败
        # 技巧：把第 3 个的目标路径设为一个目录，os.replace 会失败
        files = [
            (f1, "新正文 v2"),
            (f2, "新前情 v2"),
            (chap_dir, "这会失败"),  # 目标是目录，replace 必失败
        ]

        ok = ppm.commit_chapter_files(files)
        assert ok is False, "第 3 个文件 replace 失败应返回 False"

        # 前 2 个文件应恢复旧版内容（不是被删掉）
        assert os.path.isfile(f1), f"回滚后 {f1} 应存在（恢复旧版），不应被删掉"
        assert os.path.isfile(f2), f"回滚后 {f2} 应存在（恢复旧版），不应被删掉"

        with open(f1, encoding="utf-8") as f:
            assert f.read() == old_content_1, f"{f1} 应恢复旧版内容"
        with open(f2, encoding="utf-8") as f:
            assert f.read() == old_content_2, f"{f2} 应恢复旧版内容"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_commit_failure_leaves_no_tmp_files():
    """commit 失败后，不应有 .tmp 文件残留。"""
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        ppm = _make_ppm(tmp)
        chap_dir = os.path.join(tmp, "02_章节", "第002章")
        os.makedirs(chap_dir, exist_ok=True)

        f1 = os.path.join(chap_dir, "正文.md")
        files = [
            (f1, "测试正文"),
            (chap_dir, "失败文件"),  # 目标是目录，必失败
        ]
        ppm.commit_chapter_files(files)

        # 检查没有 .tmp 文件残留
        for root, _dirs, files_list in os.walk(tmp):
            for fname in files_list:
                assert not fname.endswith(".tmp"), f"失败后不应有 tmp 文件残留: {os.path.join(root, fname)}"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
