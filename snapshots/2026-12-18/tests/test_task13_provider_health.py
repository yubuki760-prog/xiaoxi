"""Task13: provider 能力描述、别名归一与按 provider 解耦的健康检查。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from core import config as C
from core import health_check as hc
from core.xiaoxi_engine import registry
from core.xiaoxi_engine.providers.local_llm_provider import LocalLLMProvider

ALIAS_CASES = [
    ("xiaoxi_api", "openai_compat"),
    ("deepseek", "openai_compat"),
    ("dashscope", "openai_compat"),
    ("volcengine", "openai_compat"),
    ("openai_compatible", "openai_compat"),
    ("openai_compat", "openai_compat"),
    ("local_llm", "local_llm"),
    ("local", "local_llm"),
    ("native", "local_llm"),
    ("local_gguf", "local_gguf"),
    ("gguf", "local_gguf"),
    ("llama_cpp", "local_gguf"),
    ("llamacpp", "local_gguf"),
    ("offline", "offline"),
]


def _checker() -> hc.HealthChecker:
    # 直接调用模型维度，不触发控制器/检查点目录等无关初始化。
    return object.__new__(hc.HealthChecker)


def _configure(monkeypatch, provider: str, **overrides):
    values = {
        "LLM_PROVIDER": provider,
        "LOCAL_GGUF_MODEL_PATH": "",
        "LOCAL_LLM_MODEL": "",
        "LOCAL_LLM_BASE_URL": "http://127.0.0.1:8080",
        "MODEL_NAME": "",
        "OPENAI_BASE_URL": "https://api.example.test/v1",
        "OPENAI_API_KEY": "test-key",
        "OPENAI_COMPATIBLE_MODEL": "test-model",
        "OLLAMA_URL": "http://127.0.0.1:11434/api/chat",
        "OLLAMA_BASE_URL": "http://127.0.0.1:11434",
    }
    values.update(overrides)
    for key, value in values.items():
        monkeypatch.setattr(C, key, value, raising=False)


def _http_ok(monkeypatch, calls):
    def fake_get(url, **kwargs):
        calls.append((url, kwargs))
        return SimpleNamespace(status_code=200)

    monkeypatch.setattr("requests.get", fake_get)


def _ollama_spy(monkeypatch, online=False):
    calls = []

    def fake_online(timeout=2.0):
        calls.append(timeout)
        return online

    monkeypatch.setattr("core.ollama_service.is_ollama_online", fake_online)
    return calls


@pytest.mark.parametrize(("alias", "canonical"), ALIAS_CASES)
def test_every_confirmed_alias_has_one_capability(alias, canonical):
    assert registry.resolve_provider_name(alias) == canonical
    capability = registry.get_provider_capability(alias)
    assert capability.name == canonical


@pytest.mark.parametrize("alias", ["openai", "cloud", "api", "compatible"])
def test_unverified_short_names_are_not_guessed(alias):
    """这些词在连接对话框中是 UI mode，不是已证实的 LLM_PROVIDER 值。"""
    assert registry.resolve_provider_name(alias) == alias
    with pytest.raises(registry.UnknownProviderError):
        registry.get_provider(alias)


def test_unknown_provider_remains_explicit():
    with pytest.raises(registry.UnknownProviderError):
        registry.get_provider("not_a_provider")
    with pytest.raises(registry.UnknownProviderError):
        registry.get_provider_capability("not_a_provider")


def test_missing_provider_config_attr_uses_documented_current_default(monkeypatch):
    if hasattr(C, "LLM_PROVIDER"):
        monkeypatch.delattr(C, "LLM_PROVIDER")
    assert registry.resolve_provider_name(registry.configured_provider_name()) == "openai_compat"


def test_offline_has_explicit_selection_error_and_capability():
    capability = registry.get_provider_capability("offline")
    assert capability.kind == "offline"
    with pytest.raises(registry.UnknownProviderError, match="尚未选定"):
        registry.get_provider("offline")


def test_missing_gguf_path_reports_exact_key_without_ollama(monkeypatch):
    _configure(monkeypatch, "local_gguf")
    ollama_calls = _ollama_spy(monkeypatch)

    result = _checker()._check_model_service()

    assert result.status == "critical"
    issue = result.issues[0]
    assert issue.type == "provider_config_missing"
    assert issue.details["config_keys"] == ["LOCAL_GGUF_MODEL_PATH"]
    assert "LOCAL_GGUF_MODEL_PATH" in issue.message + issue.suggestion
    assert "Ollama" not in issue.suggestion
    assert ollama_calls == []
    assert result.metadata["provider"] == "local_gguf"


def test_missing_api_key_reports_openai_key_only(monkeypatch):
    _configure(monkeypatch, "deepseek", OPENAI_API_KEY="")
    ollama_calls = _ollama_spy(monkeypatch)

    result = _checker()._check_model_service()

    assert result.status == "critical"
    issue = result.issues[0]
    assert issue.details["config_keys"] == ["OPENAI_API_KEY"]
    assert "OPENAI_API_KEY" in issue.suggestion
    assert "Ollama" not in issue.suggestion
    assert ollama_calls == []
    assert result.metadata["provider"] == "openai_compat"


def test_missing_openai_base_url_is_accurate(monkeypatch):
    _configure(monkeypatch, "xiaoxi_api", OPENAI_BASE_URL="")
    result = _checker()._check_model_service()
    assert result.status == "critical"
    assert result.issues[0].details["config_keys"] == ["OPENAI_BASE_URL"]


def test_local_gguf_healthy_when_file_and_dependency_ready(monkeypatch, tmp_path):
    model = tmp_path / "model.gguf"
    model.write_bytes(b"gguf")
    _configure(monkeypatch, "gguf", LOCAL_GGUF_MODEL_PATH=str(model))
    monkeypatch.setattr(hc, "_gguf_dependency_available", lambda: True, raising=False)
    ollama_calls = _ollama_spy(monkeypatch)

    result = _checker()._check_model_service()

    assert result.status == "healthy"
    assert result.score == 100.0
    assert result.issues == []
    assert ollama_calls == []


def test_ollama_offline_does_not_critical_local_gguf_or_cloud(monkeypatch, tmp_path):
    model = tmp_path / "model.gguf"
    model.write_bytes(b"gguf")
    _configure(monkeypatch, "local_gguf", LOCAL_GGUF_MODEL_PATH=str(model))
    monkeypatch.setattr(hc, "_gguf_dependency_available", lambda: True, raising=False)
    ollama_calls = _ollama_spy(monkeypatch, online=False)
    gguf_result = _checker()._check_model_service()
    assert gguf_result.status == "healthy"

    _configure(monkeypatch, "openai_compat")
    http_calls = []
    _http_ok(monkeypatch, http_calls)
    cloud_result = _checker()._check_model_service()
    assert cloud_result.status == "healthy"
    assert len(http_calls) == 1
    assert ollama_calls == []


@pytest.mark.parametrize("provider", ["local_llm", "local", "native"])
def test_local_llm_uses_its_own_base_url_and_process(monkeypatch, provider, tmp_path):
    model = tmp_path / "local.gguf"
    model.write_bytes(b"GGUF")
    _configure(monkeypatch, provider, LOCAL_GGUF_MODEL_PATH=str(model))
    monkeypatch.setattr(LocalLLMProvider, "_base_url", None)
    http_calls = []
    _http_ok(monkeypatch, http_calls)
    ollama_calls = _ollama_spy(monkeypatch)

    result = _checker()._check_model_service()

    assert result.status == "healthy"
    assert result.metadata["provider"] == "local_llm"
    assert result.metadata["provider_kind"] == "local_llm"
    assert http_calls[0][0] == "http://127.0.0.1:8080/v1/models"
    assert ollama_calls == []


def test_local_llm_missing_model_source_reports_real_keys(monkeypatch):
    _configure(monkeypatch, "native")
    result = _checker()._check_model_service()
    assert result.status == "critical"
    assert result.issues[0].type == "provider_config_missing"
    assert set(result.issues[0].details["config_keys"]) == {"LOCAL_GGUF_MODEL_PATH"}


def test_explicit_ollama_base_url_is_still_unsupported(monkeypatch):
    _configure(monkeypatch, "ollama", MODEL_NAME="test-model", OLLAMA_URL="")
    calls = _ollama_spy(monkeypatch, online=True)
    result = _checker()._check_model_service()
    assert result.status == "critical"
    assert result.issues[0].type == "provider_unsupported"
    assert calls == []


def test_local_llm_fixed_port_is_probed(monkeypatch, tmp_path):
    model = tmp_path / "local.gguf"
    model.write_bytes(b"GGUF")
    _configure(
        monkeypatch, "local", LOCAL_GGUF_MODEL_PATH=str(model), LOCAL_LLM_PORT=9000,
    )
    monkeypatch.setattr(LocalLLMProvider, "_base_url", None)
    http_calls = []
    _http_ok(monkeypatch, http_calls)
    result = _checker()._check_model_service()
    assert result.status == "healthy"
    assert http_calls[0][0] == "http://127.0.0.1:9000/v1/models"


def test_offline_health_is_explicit_degraded_not_ollama_critical(monkeypatch):
    _configure(monkeypatch, "offline")
    ollama_calls = _ollama_spy(monkeypatch)
    result = _checker()._check_model_service()
    assert result.status == "degraded"
    assert result.issues[0].type == "provider_not_selected"
    assert "尚未选择模型" in result.issues[0].message
    assert ollama_calls == []


def test_unknown_health_is_structured_critical_without_fallback(monkeypatch):
    _configure(monkeypatch, "mystery_provider")
    ollama_calls = _ollama_spy(monkeypatch)
    result = _checker()._check_model_service()
    assert result.status == "critical"
    assert result.issues[0].type == "unknown_provider"
    assert result.metadata["provider"] == "mystery_provider"
    assert ollama_calls == []


def test_explicit_ollama_reports_unsupported_without_probe(monkeypatch):
    _configure(monkeypatch, "ollama", MODEL_NAME="test-model")
    ollama_calls = _ollama_spy(monkeypatch, online=False)
    result = _checker()._check_model_service()
    assert result.status == "critical"
    assert result.issues[0].type == "provider_unsupported"
    assert "local_gguf" in result.issues[0].suggestion
    assert ollama_calls == []


def test_config_dimension_does_not_require_ollama_keys_for_gguf(monkeypatch):
    _configure(monkeypatch, "local_gguf")
    monkeypatch.delattr(C, "OLLAMA_URL", raising=False)
    monkeypatch.delattr(C, "MODEL_NAME", raising=False)
    result = _checker()._check_config_consistency()
    assert result.status == "healthy"
    assert result.issues == []


def test_loopback_health_neither_autostarts_nor_calls_ollama(monkeypatch):
    import requests

    _configure(monkeypatch, "openai_compat", OPENAI_BASE_URL="http://127.0.0.1:9/v1")
    ollama_calls = _ollama_spy(monkeypatch)

    def reject_start(*args, **kwargs):
        msg = "健康检查不得隐式启动本地/Ollama 服务"
        raise AssertionError(msg)

    monkeypatch.setattr(
        "core.xiaoxi_engine.pipeline.local_llm_server.LocalLLMServer.ensure_async",
        reject_start,
    )
    monkeypatch.setattr(
        "core.xiaoxi_engine.pipeline.local_llm_server.LocalLLMServer.ensure_for_base_url",
        reject_start,
    )

    def refuse_connection(url, **kwargs):
        msg = "offline"
        raise requests.ConnectionError(msg)

    monkeypatch.setattr("requests.get", refuse_connection)
    result = _checker()._check_model_service()
    assert result.status == "critical"
    assert result.issues[0].type == "provider_unreachable"
    assert ollama_calls == []


def test_existing_loopback_self_heal_is_python_endpoint(monkeypatch):
    from core.xiaoxi_engine.pipeline.local_llm_server import LocalLLMServer

    server = LocalLLMServer.get()
    calls = []
    monkeypatch.setattr(server, "_port_ready", lambda port, timeout=1.0: False)

    def fake_start(**kwargs):
        calls.append(kwargs)
        return "http://127.0.0.1:8080/v1"

    monkeypatch.setattr(server, "start", fake_start)
    assert server.ensure_for_base_url("http://127.0.0.1:8080/v1") is True
    assert calls and calls[0]["backend"] == "python-endpoint"


def test_local_server_rejects_ollama_explicitly(monkeypatch):
    from core.xiaoxi_engine.pipeline import local_llm_server as mod

    server = mod.LocalLLMServer()
    monkeypatch.setattr(server, "_resolve_model_path", lambda value: None)
    monkeypatch.setattr(server, "_find_llama_server", lambda: None)
    monkeypatch.setattr(
        server,
        "_find_ollama_exe",
        lambda: (_ for _ in ()).throw(AssertionError("不得探测 Ollama")),
        raising=False,
    )
    with pytest.raises(RuntimeError, match="不支持 Ollama"):
        server._launch_backend(None, "qwen", 8192, -1, "ollama")


def test_local_server_auto_launch_never_falls_back_to_ollama(monkeypatch):
    from core.xiaoxi_engine.pipeline import local_llm_server as mod

    server = mod.LocalLLMServer()
    monkeypatch.setattr(server, "_resolve_model_path", lambda value: None)
    monkeypatch.setattr(server, "_find_llama_server", lambda: None)
    monkeypatch.setattr(server, "_llama_cpp_available", lambda: False)
    monkeypatch.setattr(
        server,
        "_start_ollama_serve",
        lambda exe: (_ for _ in ()).throw(AssertionError("不得启动 Ollama")),
        raising=False,
    )
    with pytest.raises(RuntimeError, match="python-endpoint.*llama-server"):
        server._launch_backend(None, "qwen", 8192, -1, None)


def test_health_dimension_contract(monkeypatch, tmp_path):
    model = tmp_path / "model.gguf"
    model.write_bytes(b"gguf")
    _configure(monkeypatch, "local_gguf", LOCAL_GGUF_MODEL_PATH=str(model))
    monkeypatch.setattr(hc, "_gguf_dependency_available", lambda: True, raising=False)
    result = _checker()._check_model_service()
    assert result.dimension == "model_service"
    assert result.status in {"healthy", "degraded", "critical"}
    assert isinstance(result.score, float)
    assert isinstance(result.issues, list)
    assert isinstance(result.metadata, dict)
    assert isinstance(result.elapsed_ms, float)
