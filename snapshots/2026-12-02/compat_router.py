"""兼容路由层（compat_20261012）：进程内 GGUF 承载不了当前模型时的显式降级路由。

背景（根因）：Ollama 模型库中同一模型可存在 ggml-runner 私有打包与 llamacpp-runner
标准打包两种变体；私有打包进程内 llama.cpp 无法加载（wrong number of tensors）。
discovery 已做 runner 感知解析（只暴露可加载变体），但面对**未来更新的模型**
（量化/架构超出内置 llama.cpp 能力），进程内加载仍可能失败。

本层职责（架构级，非打地鼠）：
- 进程内加载出现 capability_miss 时，做一次会话级路由决策：
  配置 blob → Ollama tag 反查成立 且 Ollama 服务可用 → 路由到 ollama Provider；
- **显式降级三件套**：配置开关可控（LOCAL_GGUF_COMPAT_ROUTE）、WARN 日志、
  pipeline_trace 留痕；GUI 状态栏经 effective_override() 可见；
- 路由不成立（开关关闭 / 反查不到 tag / Ollama 不可用）→ 维持原显式报错，
  绝不包装成正常路径（对应 facade 红线「绝不静默回落 Ollama」：本路由非静默）。
"""
from __future__ import annotations

import logging
import threading

logger = logging.getLogger(__name__)

_LOCK = threading.Lock()
_DECIDED = False
_ROUTE: dict[str, str] | None = None  # {"provider": "ollama", "model": <tag>}


def reset() -> None:
    """热切换模型/provider 时清空路由决策（下次 capability_miss 重新判定）。"""
    global _DECIDED, _ROUTE
    with _LOCK:
        _DECIDED = False
        _ROUTE = None


def effective_override() -> dict[str, str] | None:
    """当前会话生效的路由决策；None = 走正常配置路径。"""
    with _LOCK:
        return dict(_ROUTE) if _ROUTE else None


def note_capability_miss() -> dict[str, str] | None:
    """进程内加载能力缺失：做一次路由决策（会话级仅一次），返回决策或 None。"""
    global _DECIDED, _ROUTE
    with _LOCK:
        if _DECIDED:
            return dict(_ROUTE) if _ROUTE else None
        _DECIDED = True
        _ROUTE = _decide()
        route = dict(_ROUTE) if _ROUTE else None
    if route:
        logger.warning(
            "⚠️ [compat_route] 进程内 GGUF 引擎无法加载当前模型（架构/量化/打包过新），"
            "显式降级路由到 Ollama 服务进程外推理：model=%s。"
            "此为显式降级（开关 LOCAL_GGUF_COMPAT_ROUTE），非静默回落。",
            route["model"],
        )
    return route


def _decide() -> dict[str, str] | None:
    from core import config

    if not bool(getattr(config, "LOCAL_GGUF_COMPAT_ROUTE", True)):
        logger.warning("⚠️ [compat_route] 开关 LOCAL_GGUF_COMPAT_ROUTE 已关闭，不路由")
        return None
    path = str(getattr(config, "LOCAL_GGUF_MODEL_PATH", "") or "")
    if not path:
        return None
    tag = _tag_for_path(path)
    if not tag:
        logger.warning(
            "⚠️ [compat_route] 配置 blob 反查不到 Ollama tag（可能指向不可加载变体），"
            "不路由；请在启动器重新选择模型。path=%s", path,
        )
        return None
    try:
        from core.ollama_service import start_ollama_service

        if not start_ollama_service(wait_seconds=8.0):
            logger.warning("⚠️ [compat_route] Ollama 服务不可用，不路由（维持显式报错）")
            return None
    except Exception as exc:
        logger.warning("⚠️ [compat_route] Ollama 服务启动异常，不路由: %s", exc)
        return None
    return {"provider": "ollama", "model": tag}


def _tag_for_path(path: str) -> str | None:
    """配置 blob 路径 → Ollama tag 反查。

    两级反查（compat_20261012）：
    1. discovery 精确路径匹配（覆盖「可加载变体但 llama_cpp 仍不认」的未来模型）；
    2. manifest 层 digest 扫描匹配（覆盖「配置指向 Ollama 私有打包 blob」——
       该 blob 不在 discovery 列表，但其 digest 必出现在所属 tag 的 manifest 里）。
    """
    import os

    norm = os.path.normcase(path)
    try:
        from core.xiaoxi_engine.pipeline.local_llm_server import discover_local_models

        for entry in discover_local_models():
            if os.path.normcase(str(entry.get("path") or "")) == norm:
                name = str(entry.get("name") or "")
                return name or None
    except Exception as exc:
        logger.warning("⚠️ [compat_route] 模型反查失败: %s", exc)

    hexd = os.path.basename(norm).replace("sha256-", "", 1)
    try:
        from core.xiaoxi_engine.pipeline.local_llm_server import _scan_manifest_tags

        return _scan_manifest_tags(hexd)
    except Exception as exc:
        logger.warning("⚠️ [compat_route] manifest 扫描反查失败: %s", exc)
    return None
