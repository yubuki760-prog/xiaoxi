"""safe_call 对 partial 等无可读元数据的 Callable 也必须保留异常契约。"""
import functools
import logging

from core.safe_exceptions import safe_call, safe_execute


def test_safe_call_partial_failure_returns_fallback_and_logs_original(caplog):
    def fail():
        message = "original boom"
        raise RuntimeError(message)

    partial = functools.partial(fail)
    with caplog.at_level(logging.ERROR):
        result = safe_call(partial, fallback_return=[], log_level="error")

    assert result == []
    assert "original boom" in caplog.text
    assert any(record.exc_info for record in caplog.records)


def test_safe_execute_wrapped_partial_failure_returns_fallback():
    def fail():
        message = "decorated boom"
        raise RuntimeError(message)

    decorated = safe_execute(fallback_return=False, log_level="error")(functools.partial(fail))
    assert decorated() is False
