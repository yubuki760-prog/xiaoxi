"""启动器不得把已停用或未知 Provider 静默显示成云端默认。"""
from __future__ import annotations

import pytest

from launcher import store


@pytest.mark.parametrize("raw,expected", [
    ("openai_compat", "xiaoxi_api"),
    ("openai_compatible", "xiaoxi_api"),
    ("deepseek", "deepseek"),
    ("local_gguf", "local_gguf"),
    ("local_llm", "local_gguf"),
    ("ollama", "ollama"),
    (" OLLAMA ", "ollama"),
    ("gpt5_not_registered", "gpt5_not_registered"),
])
def test_resolve_provider_preserves_unsupported_and_unknown_values(tmp_path, raw, expected):
    store.upsert_env(tmp_path, {"LLM_PROVIDER": raw})

    assert store.resolve_provider(tmp_path) == expected


def test_missing_provider_uses_current_cloud_default(tmp_path):
    assert store.resolve_provider(tmp_path) == "openai_compat"


@pytest.mark.parametrize("provider", ["ollama", "gpt5_not_registered", ""])
def test_settings_reject_unsupported_provider_before_cloud_collection(provider):
    error = store.provider_save_error(provider)
    assert error


@pytest.mark.parametrize("provider", [value for value, _label in store.PROVIDERS])
def test_settings_accept_known_provider_choices(provider):
    assert store.provider_save_error(provider) is None


def test_reconcile_does_not_hide_unsupported_provider(tmp_path):
    store.upsert_env(tmp_path, {"LLM_PROVIDER": "ollama"})
    store.save_profile(tmp_path, {"llm_provider": "xiaoxi_api", "api_key": "keep"})

    profile = store.reconcile_profile_provider(tmp_path)

    assert profile["llm_provider"] == "ollama"
    assert profile["api_key"] == "keep"
    assert store.load_profile(tmp_path)["llm_provider"] == "ollama"
