"""永久红线：不得通过 Ollama 进程、HTTP API 或兼容路由进行 LLM 推理。"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from core import config
from core.xiaoxi_engine import compat_router, registry


def test_ollama_is_not_a_registered_provider():
    with pytest.raises(registry.UnknownProviderError):
        registry.get_provider("ollama")
    with pytest.raises(registry.UnknownProviderError):
        registry.get_provider_capability("ollama")


def test_ollama_config_validation_is_explicit(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "ollama", raising=False)
    result = config.validate_config()
    assert result["valid"] is False
    assert any("不支持 Ollama" in error for error in result["errors"])


def test_compat_route_never_starts_or_returns_ollama(monkeypatch):
    monkeypatch.setattr(config, "LOCAL_GGUF_COMPAT_ROUTE", True, raising=False)

    def forbidden_start(*args, **kwargs):
        raise AssertionError("禁止启动 Ollama 服务")

    monkeypatch.setattr("core.ollama_service.start_ollama_service", forbidden_start)
    compat_router.reset()
    assert compat_router.note_capability_miss() is None
    assert compat_router.effective_override() is None


def test_service_control_cannot_start_ollama():
    from core import ollama_service

    with pytest.raises(RuntimeError, match="不支持 Ollama"):
        ollama_service.start_ollama_service()
    with pytest.raises(RuntimeError, match="不支持 Ollama"):
        ollama_service.ensure_model_available("qwen3.5:latest")


def test_provider_chat_fails_without_http(monkeypatch):
    from core.xiaoxi_engine.providers.ollama_provider import OllamaProvider

    def forbidden_post(*args, **kwargs):
        raise AssertionError("禁止请求 Ollama API")

    monkeypatch.setattr("requests.post", forbidden_post)
    result = OllamaProvider().chat(
        [{"role": "user", "content": "hi"}], model="m", temperature=0.7,
        max_tokens=100, timeout=5, options={}, extra={},
    )
    assert result["success"] is False
    assert "不支持 Ollama" in result["error"]
    assert result["content"] == ""


def test_shared_validator_rejects_ollama():
    settings = SimpleNamespace(MODEL_NAME="m", OLLAMA_URL="http://127.0.0.1:11434")
    problems = registry.validate_provider_config(settings, "ollama")
    assert any(problem["type"] == "provider_unsupported" for problem in problems)
