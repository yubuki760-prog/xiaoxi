# -*- coding: utf-8 -*-
"""local_gguf_provider 思考通道关闭（enable_thinking=False 注入）单测。

背景（compat_20261013）：qwen3.5 内嵌 chat 模板带思考通道，enable_thinking 缺省=开，
思考文本混入 content（冒烟实测：英文 "Thinking Process:" 开头 + 思考标签残片）。
写作产品要正文，显式关闭思考通道（与 ollama_provider 一致）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.xiaoxi_engine.providers.local_gguf_provider import (  # noqa: E402
    wrap_chat_handler_no_thinking,
)


def test_wrapper_injects_enable_thinking_false():
    """包装器必须向 chat 模板注入 enable_thinking=False。"""
    captured: dict = {}

    def base_handler(**kwargs):
        captured.update(kwargs)
        return {"ok": True}

    wrapped = wrap_chat_handler_no_thinking(base_handler)
    result = wrapped(llama=None, messages=[])
    assert result == {"ok": True}
    assert captured.get("enable_thinking") is False


def test_wrapper_caller_kwargs_win():
    """调用方显式传参优先（与 ollama_provider 的 payload.update(extra) 语义一致）。"""
    captured: dict = {}

    def base_handler(**kwargs):
        captured.update(kwargs)

    wrapped = wrap_chat_handler_no_thinking(base_handler)
    wrapped(enable_thinking=True)
    assert captured.get("enable_thinking") is True
