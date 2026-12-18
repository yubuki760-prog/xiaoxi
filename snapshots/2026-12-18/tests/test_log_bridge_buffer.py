"""LogBridge 缓冲窗口与无栈帧时的日志器回退。"""
from core import log_bridge
from core.log_bridge import LogBridge


def test_zero_and_negative_buffer_limits_return_empty():
    bridge = LogBridge(name="buffer-test")
    bridge.info("one")
    bridge.info("two")
    assert bridge.get_buffer(0) == []
    assert bridge.get_buffer(-1) == []
    assert [item["message"] for item in bridge.get_buffer(1)] == ["two"]


def test_get_logger_without_frame_falls_back_to_xiaoxi(monkeypatch):
    monkeypatch.setattr(log_bridge.inspect, "currentframe", lambda: None)
    logger = log_bridge.get_logger()
    assert logger.name == "xiaoxi"
