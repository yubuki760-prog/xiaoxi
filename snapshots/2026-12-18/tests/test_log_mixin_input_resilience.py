"""P359: 日志旁路不得因坏参数/回调/序列化/单个 logger 打断业务。"""
from __future__ import annotations

import json

from core.log_mixin import BatchLogBuffer, LogAggregator, Logger, LogLevel, LogMixin

ERR_CALLBACK = "callback down"
ERR_LOGGER = "logger down"
ERR_DISK = "disk full"


class _Service(LogMixin):
    def __init__(self, callback=None):
        self.log_callback = callback


def test_loglevel_bad_name_and_level_do_not_crash():
    assert LogLevel.from_name(None) == LogLevel.INFO
    assert LogLevel.from_name(7) == LogLevel.INFO
    assert LogLevel.from_name("warning") == LogLevel.WARN
    assert LogLevel.to_name("bad") == "INFO"


def test_log_mixin_bad_message_level_and_unhashable_message():
    messages = []
    service = _Service(lambda line: messages.append(line))
    service._log(None)
    service._log({"a": 1}, None)
    service._log(["unhashable"], "ERROR")
    assert len(messages) == 3
    assert all(isinstance(line, str) and line for line in messages)


def test_log_mixin_callback_failure_falls_back_without_raising(capsys):
    def broken(_line):
        raise RuntimeError(ERR_CALLBACK)

    service = _Service(broken)
    service._log("hello", "ERROR")
    assert "hello" in capsys.readouterr().out


def test_logger_non_serializable_extra_and_bad_message(tmp_path):
    lines = []
    logger = Logger("test", log_callback=lines.append, use_stdout=False)
    logger._write("INFO", None, {"bad": object()})
    logger.info("message", payload={"x": {1, 2}})
    assert len(lines) == 2
    assert "message" in lines[1]
    assert "payload" in lines[1]


def test_logger_bad_level_and_min_level_do_not_raise(tmp_path, monkeypatch):
    lines = []
    logger = Logger("test", min_level=None, log_callback=lines.append, use_stdout=False)
    logger._write(None, "x")
    monkeypatch.setattr(logger, "min_level", "bad")
    logger._write("INFO", "x")
    assert len(lines) == 2
    assert all("x" in line for line in lines)


def test_logger_callback_stdout_and_file_failure_do_not_raise(tmp_path, monkeypatch):
    def broken(_line):
        raise RuntimeError(ERR_LOGGER)

    logger = Logger("test", log_callback=broken, use_stdout=False,
                    file_path=tmp_path / "test.log")
    logger.info("before")

    def fail_open(*_args, **_kwargs):
        raise OSError(ERR_DISK)

    monkeypatch.setattr("builtins.open", fail_open)
    logger.info("file failure must be swallowed")
    assert logger._call_count == 2


def test_batch_buffer_bad_batch_size_and_flush_error(monkeypatch):
    logger = Logger("test", use_stdout=False)
    buffer = BatchLogBuffer(logger, batch_size=0, auto_flush=False)
    buffer.append("INFO", "one")
    buffer.append("INFO", "two")
    assert buffer.get_pending_count() == 2

    def broken_write(*_args, **_kwargs):
        raise RuntimeError(ERR_LOGGER)

    monkeypatch.setattr(logger, "_write", broken_write)
    buffer.flush()  # 不得向业务调用方抛出
    assert buffer.get_pending_count() == 0


def test_aggregator_isolates_logger_and_callback_failures():
    class BadLogger:
        def _write(self, *_args, **_kwargs):
            raise RuntimeError(ERR_LOGGER)

    lines = []
    good = Logger("good", log_callback=lines.append, use_stdout=False)
    aggregator = LogAggregator()
    aggregator.add_logger(BadLogger())
    aggregator.add_logger(good)

    def broken_callback(_line):
        raise RuntimeError(ERR_CALLBACK)

    aggregator.set_output_callback(broken_callback)
    aggregator.emit("INFO", "hello")
    assert any("hello" in line for line in lines)


def test_timed_log_never_masks_successful_result():
    from core.log_mixin import timed_log

    def bad_write(*_args, **_kwargs):
        raise RuntimeError(ERR_LOGGER)

    class BadLogger:
        _write = bad_write

    @timed_log(BadLogger())
    def value():
        return "ok"

    assert value() == "ok"


def test_logger_writes_json_safe_extra(tmp_path):
    path = tmp_path / "json.log"
    logger = Logger("json", file_path=path, use_stdout=False, format_json=True)
    logger._write("ERROR", "bad", {"extra": object()})
    data = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
    assert data["message"] == "bad"
    assert isinstance(data["extra"]["extra"], str)
