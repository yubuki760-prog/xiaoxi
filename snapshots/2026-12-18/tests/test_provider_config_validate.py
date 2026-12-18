"""Task13 TR-13.2：旧 config.validate_config 与共享 provider 能力表一致。"""

from __future__ import annotations

from types import SimpleNamespace

from core import config
from core.xiaoxi_engine.registry import validate_provider_config


def test_validate_config_uses_shared_unknown_provider_error(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "not_a_provider", raising=False)
    result = config.validate_config()
    assert result["valid"] is False
    assert any("not_a_provider" in error for error in result["errors"])


def test_validate_config_reports_openai_missing_keys(monkeypatch):
    monkeypatch.setattr(config, "LLM_PROVIDER", "deepseek", raising=False)
    monkeypatch.setattr(config, "OPENAI_BASE_URL", "", raising=False)
    monkeypatch.setattr(config, "OPENAI_API_KEY", "", raising=False)
    monkeypatch.setattr(config, "OPENAI_COMPATIBLE_MODEL", "deepseek-chat", raising=False)
    result = config.validate_config()
    assert result["valid"] is False
    joined = "\n".join(result["errors"])
    assert "OPENAI_BASE_URL" in joined
    assert "OPENAI_API_KEY" in joined


def test_shared_validator_covers_local_alias_and_offline():
    settings = SimpleNamespace(LOCAL_LLM_MODEL="", MODEL_NAME="m", LOCAL_GGUF_MODEL_PATH="model.gguf")
    assert validate_provider_config(settings, "native") == []
    assert validate_provider_config(settings, "offline") == []
