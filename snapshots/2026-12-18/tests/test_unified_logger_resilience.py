import io
import logging

from core.unified_logger import LogLevel, UnifiedLogger


class _BrokenStdout(io.StringIO):
    def write(self, value):
        raise UnicodeEncodeError("gbk", value, 0, 1, "unencodable")


def test_console_encoding_failure_does_not_break_logging(tmp_path, monkeypatch):
    logger = UnifiedLogger()
    log_file = tmp_path / "unified.log"
    logger.set_log_file(str(log_file))
    monkeypatch.setattr("sys.stdout", _BrokenStdout())

    logger.log("probe", "兜底记录", LogLevel.WARNING)

    assert "兜底记录" in log_file.read_text(encoding="utf-8")


def test_standard_log_receives_error_after_console_failure(monkeypatch):
    logger = UnifiedLogger()
    calls = []
    monkeypatch.setattr("sys.stdout", _BrokenStdout())
    monkeypatch.setattr(logger, "_standard_log", lambda *args: calls.append(args))

    logger.error("probe", "错误详情")

    assert len(calls) == 1
    assert calls[0][0] == "probe"
    assert calls[0][1] == "错误详情"


def test_module_threshold_and_level_names():
    logger = UnifiedLogger()
    logger.set_module_level("quiet", LogLevel.ERROR)

    assert logger._module_levels["quiet"] == LogLevel.ERROR
    assert logger._level_name(LogLevel.CRITICAL) == "CRITICAL"
    assert logger._level_name(999) == "INFO"
    assert logging.getLogger("probe") is not None
