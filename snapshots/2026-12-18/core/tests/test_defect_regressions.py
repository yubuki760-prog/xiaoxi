"""额外缺陷回归：事件总线 kwargs 模式 + 缓存 key 归一化 + PPM 用 layout。"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from chapter_persistence_subscriber import ChapterPersistenceSubscriber, _subscribers


def test_kwargs_call_mode():
    """事件总线 kwargs 模式调用 on_chapter_generated 应成功落盘。"""
    tmp = tempfile.mkdtemp()
    try:
        sub = ChapterPersistenceSubscriber(tmp)
        ok = sub.on_chapter_generated(
            chapter_num=3,
            content="第三章正文内容。",
            content_summary="第三章摘要。",
            timestamp="2026-10-08T10:00:00",
        )
        assert ok is True

        chap_dir = os.path.join(tmp, "02_章节", "第003章")
        assert os.path.isdir(chap_dir)
        assert os.path.isfile(os.path.join(chap_dir, "正文.md"))
        assert os.path.isfile(os.path.join(chap_dir, "前情叙述.txt"))
        assert os.path.isfile(os.path.join(chap_dir, "chapter_003.json"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_positional_dict_call_mode():
    """位置参数 dict 模式也应工作。"""
    tmp = tempfile.mkdtemp()
    try:
        sub = ChapterPersistenceSubscriber(tmp)
        data = {
            "chapter_num": 4,
            "content": "第四章正文。",
            "content_summary": "第四章摘要。",
        }
        ok = sub.on_chapter_generated(data)
        assert ok is True
        assert os.path.isfile(os.path.join(tmp, "02_章节", "第004章", "正文.md"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_subscriber_cache_abspath_key():
    """_subscribers 缓存 key 应为 abspath（register 与 ai_controller 共用同一缓存）。"""
    tmp = tempfile.mkdtemp(dir=os.getcwd())  # 同盘，避免跨盘 relpath 失败
    try:
        from chapter_persistence_subscriber import register
        # 用两种路径表示法（带尾部斜杠 / 不带）注册，应命中同一缓存
        path_a = tmp
        path_b = os.path.join(tmp, "")  # 加尾部斜杠
        bus = type("_Bus", (), {"subscribe": lambda *a, **k: None})()
        sub1 = register(bus, path_a)
        sub2 = register(bus, path_b)
        assert sub1 is sub2, "不同路径表示法应命中同一缓存实例（key 归一化为 abspath）"

        abs_path = os.path.abspath(tmp)
        assert abs_path in _subscribers, "缓存 key 应是 abspath"
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        # 清理缓存
        for k in list(_subscribers.keys()):
            if tmp in k or os.path.abspath(tmp) in k:
                del _subscribers[k]


def test_ppm_uses_project_layout():
    """PPM 初始化后应有 layout 属性（路径单门面）。"""
    from project_persistence_manager import ProjectPersistenceManager
    tmp = tempfile.mkdtemp()
    try:
        ppm = ProjectPersistenceManager(tmp)
        assert ppm.layout is not None, "PPM 应持有 ProjectLayout 实例"
        # layout 的 project_path 应匹配
        assert str(ppm.layout.project_path) == tmp or os.path.abspath(str(ppm.layout.project_path)) == os.path.abspath(tmp)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
