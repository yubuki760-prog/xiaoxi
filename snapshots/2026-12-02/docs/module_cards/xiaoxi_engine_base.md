# 模块卡 · core/xiaoxi_engine.base

> 源: `core/xiaoxi_engine/base.py` · 85 行 · 卡生成于 mtime 1791969369
> 职责: Provider 抽象：传输层无关的统一调用契约。

## 入口符号（行号定位用，禁止整读源码）
- class `ProviderError` L26
- class `BaseProvider` L30

## 调用方（谁 import 它）
- xiaoxi_engine
- xiaoxi_engine.providers.local_gguf_provider
- xiaoxi_engine.providers.local_llm_provider
- xiaoxi_engine.providers.ollama_provider
- xiaoxi_engine.providers.openai_compat_provider
- xiaoxi_engine.registry

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_json_schema_response_format.py
- tests/test_local_gguf_thinking_channel.py
- tests/test_model_connection_dialog.py
