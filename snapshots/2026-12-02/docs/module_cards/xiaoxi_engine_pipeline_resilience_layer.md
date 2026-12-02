# 模块卡 · core/xiaoxi_engine.pipeline.resilience_layer

> 源: `core/xiaoxi_engine/pipeline/resilience_layer.py` · 168 行 · 卡生成于 mtime 1792017738
> 职责: ResilienceLayer —— 错误分类 + 统一重试策略（E5）。

## 入口符号（行号定位用，禁止整读源码）
- class `RetryPolicy` L83
- def `classify_error` L32
- def `is_retryable` L72
- def `with_retry` L90

## 调用方（谁 import 它）
- xiaoxi_engine.providers.openai_compat_provider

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
