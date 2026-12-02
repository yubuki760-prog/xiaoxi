# 模块卡 · core/xiaoxi_engine.providers.openai_compat_provider

> 源: `core/xiaoxi_engine/providers/openai_compat_provider.py` · 223 行 · 卡生成于 mtime 1796045434
> 职责: OpenAI 兼容 Provider：云端可售卖传输层（E2/E3 新出口）。

## 入口符号（行号定位用，禁止整读源码）
- class `OpenAICompatProvider` L43
- def `_extract_usage` L21

## 调用方（谁 import 它）
- xiaoxi_engine.providers
- xiaoxi_engine.registry

## 它依赖的 core 模块
- fallback_trace
- schema_guard
- xiaoxi_engine.base
- xiaoxi_engine.pipeline.local_llm_server
- xiaoxi_engine.pipeline.resilience_layer
- xiaoxi_engine.providers._openai_protocol

## 读取的配置键
- （无）

## 相关测试
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_json_schema_response_format.py
- tests/test_local_gguf_thinking_channel.py
- tests/test_model_connection_dialog.py
