"""usage 是诊断信息：坏字段不得阻断正文，缺 total 时按子项补齐。"""
from __future__ import annotations

import pytest

from core.xiaoxi_engine.providers._openai_protocol import extract_usage
from core.xiaoxi_engine.providers.local_llm_provider import LocalLLMProvider


def test_usage_missing_and_invalid_values_are_safe():
    assert extract_usage({}) is None
    assert extract_usage({"usage": None}) is None
    usage = extract_usage({"usage": {
        "prompt_tokens": "bad", "completion_tokens": None,
        "total_tokens": object(),
    }})
    assert usage == {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0}


def test_usage_total_missing_is_sum_of_parts():
    usage = extract_usage({"usage": {"prompt_tokens": 7, "completion_tokens": 5}})
    assert usage == {"prompt_tokens": 7, "completion_tokens": 5, "total_tokens": 12}


def test_negative_or_nonfinite_usage_is_not_reported_as_consumption():
    assert extract_usage({"usage": {"prompt_tokens": -100, "completion_tokens": 50}}) is None
    assert extract_usage({"usage": {"prompt_tokens": float("nan"), "total_tokens": 0}}) is None


def test_inconsistent_total_is_not_silently_accepted():
    assert extract_usage({"usage": {
        "prompt_tokens": 7, "completion_tokens": 5, "total_tokens": 99,
    }}) is None


class _Response:
    status_code = 200

    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload


def test_local_llm_bad_usage_does_not_throw_away_content(monkeypatch):
    provider = LocalLLMProvider()
    monkeypatch.setattr(provider, "_ensure_server", lambda: "http://127.0.0.1:9")
    monkeypatch.setattr(
        "requests.post",
        lambda *_a, **_k: _Response({
            "choices": [{"message": {"content": "正文"}}],
            "usage": {"prompt_tokens": "oops", "completion_tokens": []},
        }),
    )

    result = provider.chat(
        [{"role": "user", "content": "写"}], model="m", temperature=0.7,
        max_tokens=100, timeout=5, options={}, extra={},
    )

    assert result["success"] is True
    assert result["content"] == "正文"
    assert result["usage"]["total_tokens"] == 0


def _provider(monkeypatch, payload):
    import requests

    from core import config
    from core.xiaoxi_engine.providers.openai_compat_provider import OpenAICompatProvider

    monkeypatch.setattr(config, "OPENAI_API_KEY", "test-key", raising=False)
    monkeypatch.setattr(config, "OPENAI_BASE_URL", "https://api.example.invalid/v1", raising=False)
    monkeypatch.setattr(config, "LOCAL_OPENAI_AUTOSTART", False, raising=False)
    response = payload if hasattr(payload, "status_code") else _Response(payload)
    monkeypatch.setattr(requests, "post", lambda *_a, **_k: response)
    return OpenAICompatProvider()


def _chat(provider):
    return provider.chat(
        [{"role": "user", "content": "写一章"}], model="m", temperature=0.7,
        max_tokens=100, timeout=5, options={}, extra={},
    )


def _message(content):
    return {"choices": [{"message": {"content": content}}]}


def test_provider_rejects_http_200_error_body(monkeypatch):
    provider = _provider(monkeypatch, {"error": {"message": "rate limited"}})
    result = _chat(provider)
    assert result["success"] is False
    assert result["content"] == ""
    assert "rate limited" in result["error"]


@pytest.mark.parametrize("payload", [
    {}, {"choices": []}, {"choices": [{}]}, {"choices": [{"message": {}}]},
    _message(None), _message("   "),
])
def test_provider_rejects_missing_or_blank_choices(monkeypatch, payload):
    result = _chat(_provider(monkeypatch, payload))
    assert result["success"] is False
    assert result["content"] == ""
    assert result["error"]


def test_provider_rejects_invalid_json(monkeypatch):
    class BadJSON(_Response):
        def json(self):
            raise ValueError("not json")

    result = _chat(_provider(monkeypatch, BadJSON({})))
    assert result["success"] is False
    assert result["content"] == ""


@pytest.mark.parametrize("content", [{"text": "bad"}, [{"text": "bad"}], 0, False])
def test_provider_rejects_non_string_content_without_python_repr(monkeypatch, content):
    result = _chat(_provider(monkeypatch, _message(content)))
    assert result["success"] is False
    assert result["content"] == ""


def test_provider_accepts_openai_text_content_parts(monkeypatch):
    parts = [{"type": "text", "text": "第一段"}, {"type": "text", "text": "第二段"}]
    result = _chat(_provider(monkeypatch, _message(parts)))
    assert result["success"] is True
    assert result["content"] == "第一段\n第二段"


def test_local_provider_rejects_http_200_error_body(monkeypatch):
    provider = LocalLLMProvider()
    monkeypatch.setattr(provider, "_ensure_server", lambda: "http://127.0.0.1:9")
    monkeypatch.setattr(
        "requests.post", lambda *_a, **_k: _Response({"error": {"message": "local failure"}}),
    )
    result = provider.chat(
        [{"role": "user", "content": "写"}], model="m", temperature=0.7,
        max_tokens=100, timeout=5, options={}, extra={},
    )
    assert result["success"] is False
    assert result["content"] == ""
    assert "local failure" in result["error"]
