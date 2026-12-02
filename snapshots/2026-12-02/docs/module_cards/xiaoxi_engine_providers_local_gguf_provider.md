# 模块卡 · core/xiaoxi_engine.providers.local_gguf_provider

> 源: `core/xiaoxi_engine/providers/local_gguf_provider.py` · 302 行 · 卡生成于 mtime 1792398259
> 职责: 本地 GGUF Provider：进程内直接加载 GGUF 模型文件（零 Ollama 服务依赖）。

## 入口符号（行号定位用，禁止整读源码）
- class `LocalGGUFProvider` L69
- def `wrap_chat_handler_no_thinking` L33
- def `build_response_format` L49

## 调用方（谁 import 它）
- xiaoxi_engine.registry

## 它依赖的 core 模块
- fallback_trace
- xiaoxi_engine.base
- xiaoxi_engine.providers.gguf_chat_format

## 读取的配置键
- （无）

## 相关测试
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_json_schema_response_format.py
- tests/test_local_gguf_thinking_channel.py
- tests/test_model_connection_dialog.py
