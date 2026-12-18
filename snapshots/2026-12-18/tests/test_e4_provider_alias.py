"""E4 收尾：UI 值 → registry 注册名归一化映射 + 超时键统一（TDD）。

实况溯源（2026-10-04）：启动器设置界面（launcher/settings.py + launcher/store.py）
已由 L 线/总控线真实实现 llm_provider 写入（profile + .env 三段式校验），
UI 五选一值为 ollama / xiaoxi_api / deepseek / dashscope / volcengine。
但 core/xiaoxi_engine/registry 只注册 ollama / openai_compat ——
UI 云端四值会直接抛 UnknownProviderError，E4「UI 五选一真实映射到 Provider」断链。
同理 settings 写入的 LLM_API_TIMEOUT 与 core 消费的 OPENAI_COMPATIBLE_TIMEOUT 键名分裂。

本测试锁定：
1. UI 五值 + 文档写法全部归一到 registry 注册名（云端→openai_compat）；
2. 未知值仍显式抛 UnknownProviderError（禁止静默回落，红线）；
3. 超时读取链 LLM_API_TIMEOUT（UI 主键）→ OPENAI_COMPATIBLE_TIMEOUT → 120。
"""
import pytest

from core.xiaoxi_engine.providers.openai_compat_provider import OpenAICompatProvider
from core.xiaoxi_engine.registry import (
    UnknownProviderError,
    get_provider,
    resolve_provider_name,
)

# ---------- 1. UI 五选一 + 文档写法归一化 ----------

@pytest.mark.parametrize("ui_value", [
    "xiaoxi_api", "deepseek", "dashscope", "volcengine",
])
def test_ui_cloud_values_resolve_to_openai_compat(ui_value):
    """UI 云端四值（launcher/store.py PROVIDERS）必须映射到 OpenAICompatProvider。"""
    assert resolve_provider_name(ui_value) == "openai_compat"
    assert isinstance(get_provider(ui_value), OpenAICompatProvider)


def test_ui_ollama_value_is_explicitly_unsupported():
    """旧 UI 值不得重新注册为推理 Provider，也不能静默归一到其他后端。"""
    assert resolve_provider_name("ollama") == "ollama"
    with pytest.raises(UnknownProviderError):
        get_provider("ollama")


def test_documented_openai_compatible_spelling_resolves():
    """文档/早期设计写法 openai_compatible 同样归一（消灭命名分裂）。"""
    assert resolve_provider_name("openai_compatible") == "openai_compat"
    assert isinstance(get_provider("openai_compatible"), OpenAICompatProvider)


def test_case_and_whitespace_tolerated():
    """大小写与首尾空格容忍（UI/手工 .env 编辑常见）。"""
    assert resolve_provider_name(" DeepSeek ") == "openai_compat"
    assert isinstance(get_provider("DashScope"), OpenAICompatProvider)


# ---------- 2. 未知值显式失败（红线：禁止静默回落 Ollama） ----------

def test_unknown_value_still_raises():
    with pytest.raises(UnknownProviderError):
        get_provider("gpt5_not_registered")


def test_unknown_value_not_aliased_to_ollama():
    """未知值绝不归一到 ollama（打地鼠禁止）。"""
    assert resolve_provider_name("gpt5_not_registered") == "gpt5_not_registered"


# ---------- 3. 默认路径（config.LLM_PROVIDER）同样归一 ----------

def test_default_path_resolves_ui_value(monkeypatch):
    """get_provider() 不带参时读 config.LLM_PROVIDER，UI 值必须同样归一。"""
    from core import config
    monkeypatch.setattr(config, "LLM_PROVIDER", "volcengine", raising=False)
    assert isinstance(get_provider(), OpenAICompatProvider)


# ---------- 4. 超时键统一：UI 主键优先，旧键兼容，缺省 120 ----------

def test_timeout_prefers_llm_api_timeout(monkeypatch):
    """launcher/settings.py 写 LLM_API_TIMEOUT —— UI 主键必须优先生效。"""
    from core import config
    monkeypatch.setattr(config, "LLM_API_TIMEOUT", 45, raising=False)
    monkeypatch.setattr(config, "OPENAI_COMPATIBLE_TIMEOUT", 999, raising=False)
    p = OpenAICompatProvider()
    assert p._resolve_timeout(None) == 45


def test_timeout_falls_back_to_config_key(monkeypatch):
    """无 UI 主键时取 config 定义键 OPENAI_COMPATIBLE_TIMEOUT。"""
    from core import config
    monkeypatch.setattr(config, "LLM_API_TIMEOUT", None, raising=False)
    monkeypatch.setattr(config, "OPENAI_COMPATIBLE_TIMEOUT", 999, raising=False)
    p = OpenAICompatProvider()
    assert p._resolve_timeout(None) == 999


def test_timeout_explicit_arg_wins(monkeypatch):
    """显式 timeout 实参优先于一切配置（函数参数 > 配置）。"""
    from core import config
    monkeypatch.setattr(config, "LLM_API_TIMEOUT", 45, raising=False)
    p = OpenAICompatProvider()
    assert p._resolve_timeout(30) == 30


def test_timeout_default_120(monkeypatch):
    """两键全缺 → 默认 120（与 config.OPENAI_COMPATIBLE_TIMEOUT 默认值语义一致）。"""
    from core import config
    monkeypatch.setattr(config, "LLM_API_TIMEOUT", None, raising=False)
    monkeypatch.setattr(config, "OPENAI_COMPATIBLE_TIMEOUT", None, raising=False)
    p = OpenAICompatProvider()
    assert p._resolve_timeout(None) == 120


@pytest.mark.parametrize("bad_timeout", ["not-a-number", float("inf")])
def test_invalid_explicit_timeout_falls_back_to_valid_config(monkeypatch, bad_timeout):
    from core import config
    monkeypatch.setattr(config, "SAFE_TIMEOUT", 3000, raising=False)
    monkeypatch.setattr(config, "LLM_API_TIMEOUT", 45, raising=False)
    monkeypatch.setattr(config, "OPENAI_COMPATIBLE_TIMEOUT", 60, raising=False)
    provider = OpenAICompatProvider()
    assert provider._resolve_timeout(bad_timeout) == 45


def test_safe_timeout_placeholder_still_uses_ui_value(monkeypatch):
    from core import config
    monkeypatch.setattr(config, "SAFE_TIMEOUT", 3000, raising=False)
    monkeypatch.setattr(config, "LLM_API_TIMEOUT", 45, raising=False)
    provider = OpenAICompatProvider()
    assert provider._resolve_timeout(3000) == 45


def test_broken_safe_timeout_does_not_discard_valid_explicit(monkeypatch):
    from core import config
    monkeypatch.setattr(config, "SAFE_TIMEOUT", "broken", raising=False)
    provider = OpenAICompatProvider()
    assert provider._resolve_timeout(30) == 30


def test_facade_never_reroutes_capability_miss_to_ollama(monkeypatch):
    from core.xiaoxi_engine import registry
    from core.xiaoxi_engine.pipeline.facade import EngineFacade

    calls = []

    class Provider:
        def chat(self, *_args, **_kwargs):
            calls.append("primary")
            return {"success": False, "content": "", "capability_miss": True}

    def forbidden_provider(name):
        if name == "ollama":
            message = "禁止取得 Ollama Provider"
            raise AssertionError(message)
        return Provider()

    monkeypatch.setattr(registry, "get_provider", forbidden_provider)
    monkeypatch.setattr(
        "core.xiaoxi_engine.compat_router.effective_override",
        lambda: {"provider": "ollama", "model": "forbidden"},
    )
    monkeypatch.setattr(
        "core.xiaoxi_engine.compat_router.note_capability_miss",
        lambda: {"provider": "ollama", "model": "forbidden"},
    )
    result = EngineFacade._transport(
        [], "m", 0.7, 1, 1.0, {}, {}, [],
    )
    assert result["capability_miss"] is True
    assert calls == ["primary"]
