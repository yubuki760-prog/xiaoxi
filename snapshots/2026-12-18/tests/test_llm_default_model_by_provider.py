# -*- coding: utf-8 -*-
"""云端 provider 默认模型名回归（2026-12-02）。

缺陷根因：core/config.py `_call_ollama_safe_original` 在 model=None 时无条件回填
MODEL_NAME（qwen3.5:latest），污染 openai_compat_provider 的 `model or OPENAI_COMPATIBLE_MODEL`
兜底，导致直连 deepseek 报 "The supported API model names are deepseek-flash,
deepseek-v4-pro, but you passed qwen3.5:latest"。

期望：model=None 时按 provider 选默认模型——
- 云端（openai_compat / deepseek 等）→ OPENAI_COMPATIBLE_MODEL（如 deepseek-chat）
- 本地（local_gguf / ollama 等）→ MODEL_NAME（不变）
"""
import core.xiaoxi_engine as _xe
import core.llm_utils as _llm_utils
from core import config


class _FakeEngine:
    """捕获 facade.chat 收到的 model，不触网。"""

    def __init__(self):
        self.seen_model = None

    def chat(self, messages, **kwargs):
        self.seen_model = kwargs.get("model")
        return {"success": True, "content": "ok", "error": ""}


def _run_with(monkeypatch, provider):
    fake = _FakeEngine()
    monkeypatch.setattr(_xe, "get_engine_facade", lambda: fake)
    monkeypatch.setattr(config, "LLM_PROVIDER", provider)
    monkeypatch.setattr(config, "OPENAI_COMPATIBLE_MODEL", "deepseek-chat")
    monkeypatch.setattr(config, "MODEL_NAME", "qwen3.5:latest")
    ret = config._call_ollama_safe_original([{"role": "user", "content": "hi"}])
    assert ret["success"] is True, f"mock 调用应成功，实际 {ret}"
    return fake.seen_model


def test_cloud_provider_default_model_is_compat_model(monkeypatch):
    seen = _run_with(monkeypatch, "openai_compat")
    assert seen == "deepseek-chat", (
        f"云端默认模型应为 OPENAI_COMPATIBLE_MODEL=deepseek-chat，实际 {seen}"
    )


def test_local_provider_default_model_is_model_name(monkeypatch):
    seen = _run_with(monkeypatch, "local_gguf")
    assert seen == "qwen3.5:latest", (
        f"本地默认模型应为 MODEL_NAME=qwen3.5:latest，实际 {seen}"
    )


class _FakeJsonEngine:
    """JSON 链路用 facade mock：返回合法 JSON content，捕获 model。"""

    def __init__(self):
        self.seen_model = None

    def chat(self, messages, **kwargs):
        self.seen_model = kwargs.get("model")
        return {"success": True, "content": '{"a": 1}', "error": ""}


def _run_json_with(monkeypatch, call):
    fake = _FakeJsonEngine()
    monkeypatch.setattr(_xe, "get_engine_facade", lambda: fake)
    monkeypatch.setattr(config, "LLM_PROVIDER", "openai_compat")
    monkeypatch.setattr(config, "OPENAI_COMPATIBLE_MODEL", "deepseek-chat")
    monkeypatch.setattr(config, "MODEL_NAME", "qwen3.5:latest")
    ret = call()
    assert ret.get("success") is True, f"JSON mock 调用应成功，实际 {ret}"
    return fake.seen_model


def test_call_ollama_json_cloud_default_model(monkeypatch):
    """call_ollama_json 不传 model 时，云端应发 OPENAI_COMPATIBLE_MODEL 而非 MODEL_NAME。"""
    seen = _run_json_with(
        monkeypatch,
        lambda: config.call_ollama_json([{"role": "user", "content": "hi"}]),
    )
    assert seen == "deepseek-chat", (
        f"call_ollama_json 云端默认模型应为 deepseek-chat，实际 {seen}"
    )


def test_llm_call_cloud_default_model(monkeypatch):
    """llm_call 不传 model 时（原硬编码 model=MODEL_NAME），云端应发 deepseek-chat。"""
    seen = _run_json_with(
        monkeypatch,
        lambda: _llm_utils.llm_call("hi"),
    )
    assert seen == "deepseek-chat", (
        f"llm_call 云端默认模型应为 deepseek-chat，实际 {seen}"
    )
