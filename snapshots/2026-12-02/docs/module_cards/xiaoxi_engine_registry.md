# 模块卡 · core/xiaoxi_engine.registry

> 源: `core/xiaoxi_engine/registry.py` · 125 行 · 卡生成于 mtime 1792017676
> 职责: Provider 注册表：按 config.LLM_PROVIDER 真分流（E3）。

## 入口符号（行号定位用，禁止整读源码）
- class `UnknownProviderError` L12
- def `resolve_provider_name` L45
- def `register_provider` L51
- def `get_provider` L56
- def `reset_providers` L81
- def `_bootstrap` L112

## 调用方（谁 import 它）
- gui
- llm_utils
- model_connection_dialog
- xiaoxi_engine

## 它依赖的 core 模块
- xiaoxi_engine.base
- xiaoxi_engine.compat_router
- xiaoxi_engine.providers.local_gguf_provider
- xiaoxi_engine.providers.local_llm_provider
- xiaoxi_engine.providers.ollama_provider
- xiaoxi_engine.providers.openai_compat_provider

## 读取的配置键
- `LLM_PROVIDER`

## 相关测试
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_json_schema_response_format.py
- tests/test_local_gguf_thinking_channel.py
- tests/test_model_connection_dialog.py
