"""Task 4 红测：真实挂点接入（ai_controller 注册落盘订阅方）。"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


def _read_source(module_name: str) -> str:
    src_path = os.path.join(os.path.dirname(__file__), "..", f"{module_name}.py")
    with open(src_path, encoding="utf-8") as f:
        return f.read()


def _read_ai_ctrl():
    """控制器已拆为 Mixin；聚合读取保留原有源码护栏覆盖面。"""
    parts = ["ai_controller", "ai_controller_helpers", "ai_controller_writing_entry_mixin"]
    return "\n".join(_read_source(name) for name in parts)


def test_ai_controller_has_persistence_wiring():
    """源码护栏：ai_controller.py 含 chapter_persistence_subscriber 引用。"""
    src = _read_ai_ctrl()
    assert "chapter_persistence_subscriber" in src, \
        "ai_controller 应引用 chapter_persistence_subscriber（注册落盘订阅方）"


def test_chapter_generated_payload_complete():
    """真实发布器应向总线投递订阅方所需的完整 chapter.generated 载荷。"""
    from types import SimpleNamespace

    from core.chapter_accepted_effects import publish_accepted_events

    class _Bus:
        def __init__(self):
            self.events = []

        def publish(self, event_name, **payload):
            self.events.append((event_name, payload))

    bus = _Bus()
    service = SimpleNamespace(
        task_id="task-1", task_plan={},
        controller=SimpleNamespace(event_bus=bus),
    )
    decision = SimpleNamespace(
        quality_status="passed", disposition=None, passed=True, score=90,
        coverage=1.0, unverified=[], score_basis="test",
    )
    publish_accepted_events(
        service, 1, "正文内容", {"summary": "本章摘要"},
        {"content_hash": "hash-1", "event_id": "event-1"}, decision=decision,
    )

    generated = [payload for name, payload in bus.events if name == "chapter.generated"]
    assert len(generated) == 1, f"应恰好发布一次 chapter.generated: {bus.events}"
    payload = generated[0]
    assert payload["chapter_num"] == 1
    assert payload["content"] == "正文内容"
    assert payload["content_summary"] == "本章摘要"
    assert payload["timestamp"]


def test_persistence_module_uses_ppm_and_layout():
    """源码护栏：落盘订阅方模块使用 PPM 和 ProjectLayout（路径单门面）。"""
    sub_path = os.path.join(os.path.dirname(__file__), "..", "chapter_persistence_subscriber.py")
    with open(sub_path, encoding="utf-8") as f:
        src = f.read()
    has_ppm = "get_persistence_manager" in src or "ProjectPersistenceManager" in src
    has_layout = "ProjectLayout" in src or "project_layout" in src
    assert has_ppm, "落盘订阅方应使用 PPM（单门面）"
    assert has_layout, "落盘订阅方应使用 ProjectLayout（路径权威）"


def test_chapter_completed_untouched():
    """源码护栏：chapter.completed 事件发布未被修改（保持兼容）。"""
    src = _read_source("chapter_application_service") + "\n" + _read_ai_ctrl()
    idx = src.find('"chapter.completed"')
    assert idx > 0, "chapter.completed 事件应保留"
    snippet = src[idx:idx+400]
    assert "chapter_num" in snippet or "word_count" in snippet


def test_persistence_failure_does_not_break_flow():
    """源码护栏：落盘调用被 try/except 包裹（失败不中断主流程，质量零影响）。"""
    src = _read_ai_ctrl()
    # 查找落盘代码附近有 try 和 log_suppressed_exception
    idx = src.find("chapter_persistence_subscriber")
    assert idx > 0
    # 向前向后各 500 字符内应有 try/except 防护
    window = src[max(0,idx-200):idx+1500]
    assert "except" in window, "落盘代码应有异常捕获（失败不中断主流程）"
    assert "log_suppressed_exception" in window, "落盘失败应走 log_suppressed_exception"
