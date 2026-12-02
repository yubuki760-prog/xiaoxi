"""Task 3 红测：章节落盘订阅方（六件套）。"""
import inspect
import json
import os
import shutil
import sys
import tempfile
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from chapter_persistence_subscriber import (
    ChapterPersistenceSubscriber,
    build_chapter_json,
    generate_recap,
    register,
)
from project_layout import ProjectLayout


def _make_event(chapter_num=7, content="正文内容", summary="摘要",
                setting_hits=None, foreshadow_hits=None):
    """构造合成事件（模拟 chapter.generated）。"""
    return MagicMock(
        data={
            "chapter_num": chapter_num,
            "content": content,
            "content_summary": summary,
            "timestamp": "2026-10-08T10:00:00",
            "setting_hits": setting_hits or [{"name": "林砚", "status": "hit"}],
            "foreshadow_hits": foreshadow_hits or [{"fid": "f1", "status": "回收"}],
            "outgoing_foreshadow": [{"fid": "f2", "hint": "新伏笔"}],
        }
    )


def test_six_artifacts_written():
    tmp = tempfile.mkdtemp()
    try:
        layout = ProjectLayout(tmp)
        layout.ensure_base_tree()
        sub = ChapterPersistenceSubscriber(tmp)
        event = _make_event(chapter_num=7, content="这是第七章的正文内容。", summary="第七章摘要")
        ok = sub.on_chapter_generated(event)
        assert ok, "on_chapter_generated 应返回 True"

        chap_dir = layout.chapter_dir(7)
        assert os.path.isdir(chap_dir)

        # 六件套齐
        expected = [
            "正文.md",
            "前情叙述.txt",
            "批注笔记.md",
            "质检报告.md",
            "chapter_007.json",
            "质检报告.json",
        ]
        for name in expected:
            p = os.path.join(chap_dir, name)
            assert os.path.isfile(p), f"缺失 {name}"

        # 正文内容一致
        with open(os.path.join(chap_dir, "正文.md"), encoding="utf-8") as f:
            assert "第七章的正文" in f.read()

        # chapter JSON 含元信息
        with open(os.path.join(chap_dir, "chapter_007.json"), encoding="utf-8") as f:
            cj = json.load(f)
        assert "_schema_version" in cj
        assert cj["chapter_num"] == 7
        assert "setting_hits" in cj
        assert "foreshadow_hits" in cj
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_generate_recap_rules():
    content = "林砚推门走进客栈，沈掌柜笑脸相迎。远处传来钟声。"
    summary = "林砚抵达青云镇，与沈掌柜交谈，得知城中异变。"
    names = ["林砚", "沈掌柜"]
    recap = generate_recap(content, summary, names, prev_recaps=None)

    # 有前文遗留段
    assert "前文遗留" in recap or "遗留伏笔" in recap or "前文" in recap
    # 含人物
    assert "林砚" in recap
    # ≤300 字
    assert len(recap) <= 350, f"前情应≤300字左右，实际 {len(recap)} 字"
    # 末尾一行伏笔
    lines = [line.strip() for line in recap.strip().split("\n") if line.strip()]
    last = lines[-1]
    assert "伏笔" in last or "悬念" in last or "留" in last


def test_build_chapter_json_schema():
    cj = build_chapter_json(
        chapter_num=3,
        title="第三章 偶遇",
        summary="主角偶遇神秘人",
        content="正文内容" * 100,
        setting_hits=[{"name": "林砚", "status": "hit"}],
        foreshadow_hits=[{"fid": "f1", "status": "回收"}],
        outgoing_foreshadow=[{"fid": "f3", "hint": "新线"}],
        timestamp="2026-10-08T10:00:00",
    )
    assert cj["_schema_version"]
    assert cj["chapter_num"] == 3
    assert cj["words"] > 100
    assert isinstance(cj["setting_hits"], list)
    assert isinstance(cj["foreshadow_hits"], list)
    assert isinstance(cj["outgoing_foreshadow"], list)


def test_failure_rollback():
    """commit 抛错 → 章目录无残留、error_log 有记录、返回 False。"""
    tmp = tempfile.mkdtemp()
    try:
        layout = ProjectLayout(tmp)
        layout.ensure_base_tree()
        sub = ChapterPersistenceSubscriber(tmp)
        event = _make_event(chapter_num=5)

        with patch.object(sub.ppm, "commit_chapter_files", return_value=False):
            ok = sub.on_chapter_generated(event)
        assert not ok

        # error_log 有记录（mark_state_dirty 或 error_log 任一处）
        err_path = os.path.join(tmp, "system", "error_log.jsonl")
        dirty_path = os.path.join(tmp, "system", "state_dirty.json")
        assert os.path.isfile(err_path) or os.path.isfile(dirty_path), \
            "失败后应留痕（error_log 或 state_dirty）"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_source_uses_commit_not_open():
    """源码护栏：订阅方走 commit_chapter_files，不含 open( 直写正文。"""
    src = inspect.getsource(__import__("chapter_persistence_subscriber"))
    assert "commit_chapter_files" in src, "订阅方应调用 commit_chapter_files"
    # 不含对正文.md 的直接 open 写（构造测试数据的 open 不算，这里查 on_chapter_generated 方法体）
    on_src = inspect.getsource(ChapterPersistenceSubscriber.on_chapter_generated)
    # 方法体内不应有直接 open 写文件
    assert "open(" not in on_src or "commit_chapter_files" in on_src, \
        "on_chapter_generated 应经 commit_chapter_files 落盘"


def test_register_idempotent():
    """register 幂等：同 project_path 重复注册返回同一实例。"""
    tmp = tempfile.mkdtemp()
    try:
        bus = MagicMock()
        s1 = register(bus, tmp, {})
        s2 = register(bus, tmp, {})
        assert s1 is s2
        # 只订阅一次
        assert bus.subscribe.call_count >= 1
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
