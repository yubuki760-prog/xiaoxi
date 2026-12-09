"""工程隔离性缺陷回归测试：事件载荷 + 订阅方归属校验。"""
import os
import shutil
import sys
import tempfile

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _read_ai_ctrl():
    src_path = os.path.join(
        os.path.dirname(__file__), "..", "chapter_application_service.py",
    )
    with open(src_path, encoding="utf-8") as f:
        return f.read()


def test_event_payload_has_project_dir():
    """源码护栏：chapter.generated 事件发布处携带 project_dir 字段。"""
    src = _read_ai_ctrl()
    # 找到 publish chapter.generated 的代码段
    idx = -1
    search_from = 0
    while True:
        found = src.find('"chapter.generated"', search_from)
        if found < 0:
            break
        context_start = max(0, found - 200)
        context_end = min(len(src), found + 800)
        if ".publish(" in src[context_start:context_end]:
            idx = found
            break
        search_from = found + 1
    assert idx > 0, "应存在发布 chapter.generated 事件的代码"
    snippet = src[max(0,idx-800):idx+400]
    assert "project_dir" in snippet, "事件载荷应含 project_dir 字段（订阅方归属校验用）"


def test_subscriber_has_project_dir_attr():
    """落盘订阅方实例应持有 project_path 用于归属校验。"""
    from chapter_persistence_subscriber import ChapterPersistenceSubscriber
    tmp = tempfile.mkdtemp()
    try:
        sub = ChapterPersistenceSubscriber(tmp)
        assert hasattr(sub, "project_path") or hasattr(sub, "project_dir")
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def test_register_filters_by_project_dir():
    """register() 注册的订阅方在事件回调中应校验 project_dir，
    不属于本工程的事件不触发落盘（防全局事件总线串扰）。
    """
    from chapter_persistence_subscriber import _subscribers, register
    tmp1 = tempfile.mkdtemp(dir=os.getcwd())
    tmp2 = tempfile.mkdtemp(dir=os.getcwd())
    try:
        # 注册两个工程的订阅方
        class FakeBus:
            def __init__(self):
                self.callback = None
            def subscribe(self, event_name, callback):
                self.callback = callback

        bus1 = FakeBus()
        register(bus1, tmp1)
        os.path.abspath(tmp1)

        # 给工程1发属于工程2的事件 → 不应落盘
        bus1.callback(
            chapter_num=1,
            content="测试",
            content_summary="测试",
            project_dir=tmp2,  # 事件属于 tmp2
        )
        # 工程1的章节目录不应被创建
        chap1_dir = os.path.join(tmp1, "02_章节", "第001章")
        assert not os.path.exists(chap1_dir), \
            "不属于本工程的事件不应触发落盘（防串扰）"

        # 给工程1发属于工程1的事件 → 应落盘
        bus1.callback(
            chapter_num=1,
            content="测试",
            content_summary="测试",
            project_dir=tmp1,  # 事件属于 tmp1
        )
        assert os.path.exists(chap1_dir), "属于本工程的事件应正常落盘"
    finally:
        for p in [tmp1, tmp2]:
            shutil.rmtree(p, ignore_errors=True)
            k = os.path.abspath(p)
            if k in _subscribers:
                del _subscribers[k]


def test_missing_project_dir_still_works():
    """事件不带 project_dir 时兼容旧行为（默认落盘，不做校验）。"""
    from chapter_persistence_subscriber import ChapterPersistenceSubscriber
    tmp = tempfile.mkdtemp(dir=os.getcwd())
    try:
        sub = ChapterPersistenceSubscriber(tmp)
        ok = sub.on_chapter_generated(
            chapter_num=2,
            content="测试",
            content_summary="测试",
            # 不传 project_dir
        )
        assert ok is True
        assert os.path.isfile(os.path.join(tmp, "02_章节", "第002章", "正文.md"))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
