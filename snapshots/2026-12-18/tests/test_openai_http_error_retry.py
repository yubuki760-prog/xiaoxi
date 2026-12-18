"""真实 OpenAI 协议错误体必须保留 HTTP 状态并驱动正确重试策略。"""
from types import SimpleNamespace

import pytest

from core.xiaoxi_engine.pipeline.resilience_layer import classify_error, with_retry
from core.xiaoxi_engine.providers._openai_protocol import http_error_result


def _error(status_code: int, message: str = "Service temporarily unavailable"):
    response = SimpleNamespace(status_code=status_code)
    return http_error_result(response, {"error": {"message": message}})


def test_503_message_without_status_is_retryable_and_retried():
    result = _error(503)
    assert "Service temporarily unavailable" in result["error"]
    assert "503" in result["error"]
    calls = 0

    def attempt(_index):
        nonlocal calls
        calls += 1
        return result

    final = with_retry(attempt)
    assert calls == 2
    assert final is result


def test_existing_numeric_message_still_gets_unambiguous_http_marker():
    result = _error(500, "upstream returned 500 while processing")
    assert result["error"].startswith("HTTP Error 500: ")
    assert classify_error(result["error"]) == "http_5xx"


@pytest.mark.parametrize("status_code", [401, 403, 404])
def test_auth_and_missing_model_status_are_not_retried(status_code):
    result = _error(status_code, "request rejected")
    calls = 0

    def attempt(_index):
        nonlocal calls
        calls += 1
        return result

    final = with_retry(attempt)
    assert calls == 1
    assert final is result


@pytest.mark.parametrize("status_code", [408, 429])
def test_transient_request_status_without_keywords_is_retryable(status_code):
    result = _error(status_code, "please try again later")
    assert classify_error(result["error"]) == "http_5xx"


def test_real_provider_chat_retries_503_then_returns_content(monkeypatch):
    import requests

    from core import config
    from core.xiaoxi_engine.providers.openai_compat_provider import OpenAICompatProvider

    monkeypatch.setattr(config, "OPENAI_API_KEY", "test-key", raising=False)
    monkeypatch.setattr(config, "OPENAI_BASE_URL", "https://api.example.invalid/v1", raising=False)
    monkeypatch.setattr(config, "LOCAL_OPENAI_AUTOSTART", False, raising=False)
    unavailable = SimpleNamespace(
        status_code=503,
        json=lambda: {"error": {"message": "Service temporarily unavailable"}},
    )
    success = SimpleNamespace(
        status_code=200,
        json=lambda: {"choices": [{"message": {"content": "正文"}}]},
    )
    responses = iter([unavailable, success])
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs["timeout"]))
        return next(responses)

    monkeypatch.setattr(requests, "post", fake_post)
    provider = OpenAICompatProvider()
    result = provider.chat(
        [{"role": "user", "content": "写一章"}],
        model="test-model", temperature=0.7, max_tokens=100,
        timeout=30, options={}, extra={},
    )
    assert result["success"] is True
    assert result["content"] == "正文"
    assert len(calls) == 2
