"""Provider 注册表：按 config.LLM_PROVIDER 真分流（E3）。

原状：LLM_PROVIDER / OPENAI_COMPATIBLE_MODEL 定义了没有任何消费者（假开关）。
现在：get_provider() 是唯一分流点，未知值显式抛 UnknownProviderError。
"""

import contextlib

from .base import BaseProvider


class UnknownProviderError(ValueError):
    """未知 LLM_PROVIDER —— 显式失败，禁止静默回落 Ollama（打地鼠禁止）。"""


_REGISTRY: dict[str, type[BaseProvider]] = {}

# E4 归一化映射：启动器设置界面写入的 UI 值 → registry 注册名。
# 溯源（2026-10-04）：launcher/store.py PROVIDERS 的 UI 五选一值为
#   ollama / xiaoxi_api / deepseek / dashscope / volcengine
# 由 launcher/settings.py 真实写入 profile + .env 的 LLM_PROVIDER。
# 云端四值语义同为 OpenAI 兼容端点（{base_url}/chat/completions），统一归 openai_compat；
# openai_compatible 为文档/早期设计写法，一并收录消灭命名分裂。
# 未收录的值原样传给 _REGISTRY 查找 → 仍显式抛 UnknownProviderError（禁止静默回落）。
_PROVIDER_ALIASES: dict[str, str] = {
    "ollama": "ollama",
    "xiaoxi_api": "openai_compat",
    "deepseek": "openai_compat",
    "dashscope": "openai_compat",
    "volcengine": "openai_compat",
    "openai_compatible": "openai_compat",
    "openai_compat": "openai_compat",
    # 本地推理（自动启停，跳过 Ollama 手动操作）
    "local_llm": "local_llm",
    "local": "local_llm",
    "native": "local_llm",
    # 本地 GGUF 进程内推理（零 Ollama 服务依赖，llama-cpp-python）
    "local_gguf": "local_gguf",
    "gguf": "local_gguf",
    "llama_cpp": "local_gguf",
    "llamacpp": "local_gguf",
}


def resolve_provider_name(name: str) -> str:
    """UI 值/文档写法归一化到 registry 注册名（不识别的值原样返回）。"""
    key = str(name).strip().lower()
    return _PROVIDER_ALIASES.get(key, key)


def register_provider(name: str, cls: type[BaseProvider]) -> None:
    """注册 Provider 类（测试可注入 stub Provider）。"""
    _REGISTRY[name.strip().lower()] = cls


def get_provider(name: str | None = None) -> BaseProvider:
    """按 name 或 config.LLM_PROVIDER 返回 Provider 实例。

    name 优先于配置；配置缺失回退 "ollama"（默认值语义，非静默降级）。
    UI 值经 resolve_provider_name 归一化后再查注册表（E4）。
    """
    if name is None:
        from core import config as _cfg
        name = getattr(_cfg, "LLM_PROVIDER", "ollama") or "ollama"
    key = resolve_provider_name(name)
    if key == "offline":
        # 安装器「稍后再选」/未选定模型的合法状态——报错信息引导用户配置，而非报"未注册"
        msg = "尚未选定本地模型（LLM_PROVIDER=offline）。请在启动器「📁 本地模型文件」中选择模型后再对话。"
        raise UnknownProviderError(
            msg
        )
    if key not in _REGISTRY:
        msg = f"LLM_PROVIDER={name!r} 未注册，可选：{sorted(_REGISTRY)}"
        raise UnknownProviderError(
            msg
        )
    return _REGISTRY[key]()


def reset_providers() -> list[str]:
    """丢弃 Provider 的进程级缓存，供 .env 热切换（免重启）后重建。

    get_provider() 每次 new 出新实例、本身无状态；真正跨切换残留的是 Provider
    类上的进程级缓存（LocalGGUFProvider._instance 单例 + _model 已加载模型句柄）——
    不清理会把旧 provider 的模型/连接带进新模式（切换后仍走本地模型的实锤根因之一）。
    返回被清理的类名列表，便于日志溯源。
    """
    cleared: list[str] = []
    for cls in _REGISTRY.values():
        touched = False
        for attr in ("_instance", "_model"):
            if hasattr(cls, attr):
                with contextlib.suppress(Exception):
                    setattr(cls, attr, None)
                    touched = True
        # compat_20261012：加载失败缓存按 path 键控，换模型文件后须清空，
        # 否则同路径修复后的模型仍被旧失败结论挡在门外
        if hasattr(cls, "_load_errors"):
            with contextlib.suppress(Exception):
                cls._load_errors = {}
                touched = True
        if touched:
            cleared.append(cls.__name__)
    # 兼容路由决策为会话级：热切换后重新判定
    with contextlib.suppress(Exception):
        from core.xiaoxi_engine import compat_router
        compat_router.reset()
    return cleared


def _bootstrap() -> None:
    """注册内置 Provider。延迟 import 避免循环依赖（providers 内部读 config）。"""
    from .providers.local_gguf_provider import LocalGGUFProvider
    from .providers.local_llm_provider import LocalLLMProvider
    from .providers.ollama_provider import OllamaProvider
    from .providers.openai_compat_provider import OpenAICompatProvider

    register_provider("ollama", OllamaProvider)
    register_provider("openai_compat", OpenAICompatProvider)
    register_provider("local_llm", LocalLLMProvider)
    register_provider("local_gguf", LocalGGUFProvider)


_bootstrap()
