"""P31：qwen35 无内嵌模板时的 ChatML 补全与覆盖边界。"""
from __future__ import annotations

from types import SimpleNamespace

from core.xiaoxi_engine.providers.gguf_chat_format import (
    apply_auto_chat_format,
    resolve_chat_format,
)


def test_qwen35_without_embedded_template_uses_chatml():
    assert resolve_chat_format({"general.architecture": "qwen35"}) == "chatml"
    assert resolve_chat_format({"general.architecture": " QWEN35 "}) == "chatml"


def test_qwen35_embedded_template_is_not_overridden():
    metadata = {
        "general.architecture": "qwen35",
        "tokenizer.chat_template": "{% for message in messages %}{{ message.content }}{% endfor %}",
    }
    llm = SimpleNamespace(metadata=metadata, chat_format="chat_template.default", chat_handler=None)

    assert apply_auto_chat_format(llm) is None
    assert llm.chat_format == "chat_template.default"


def test_qwen35_replaces_only_placeholder_format():
    llm = SimpleNamespace(
        metadata={"general.architecture": "qwen35"},
        chat_format="llama-2",
        chat_handler=None,
    )

    assert apply_auto_chat_format(llm) == "chatml"
    assert llm.chat_format == "chatml"


def test_explicit_format_and_external_handler_are_respected():
    explicit = SimpleNamespace(
        metadata={"general.architecture": "qwen35"},
        chat_format="chatml-function-calling",
        chat_handler=None,
    )
    handled = SimpleNamespace(
        metadata={"general.architecture": "qwen35"},
        chat_format=None,
        chat_handler=object(),
    )

    assert apply_auto_chat_format(explicit) is None
    assert explicit.chat_format == "chatml-function-calling"
    assert apply_auto_chat_format(handled) is None
    assert handled.chat_format is None


def test_chatml_formatter_is_available_and_emits_im_start_tokens():
    from llama_cpp import llama_chat_format

    response = llama_chat_format.format_chatml([
        {"role": "system", "content": "保持连贯"},
        {"role": "user", "content": "写第一章"},
    ])

    assert "<|im_start|>system\n保持连贯<|im_end|>" in response.prompt
    assert "<|im_start|>user\n写第一章<|im_end|>" in response.prompt
    assert response.stop == "<|im_end|>"
