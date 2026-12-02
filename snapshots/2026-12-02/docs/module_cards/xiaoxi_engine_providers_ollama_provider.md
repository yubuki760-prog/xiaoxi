# 模块卡 · core/xiaoxi_engine.providers.ollama_provider

> 源: `core/xiaoxi_engine/providers/ollama_provider.py` · 189 行 · 卡生成于 mtime 1792079503
> 职责: Ollama Provider：本地引擎传输层（语义逐行迁移自 config._call_ollama_safe_original）。

## 入口符号（行号定位用，禁止整读源码）
- class `OllamaProvider` L68
- def `is_oom_message` L20
- def `_extract_content` L25
- def `_extract_usage` L37
- def `_parse_response` L51

## 调用方（谁 import 它）
- xiaoxi_engine.providers
- xiaoxi_engine.registry

## 它依赖的 core 模块
- schema_guard
- xiaoxi_engine.base
- xiaoxi_engine.pipeline.param_mapper

## 读取的配置键
- （无）

## 相关测试
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_json_schema_response_format.py
- tests/test_local_gguf_thinking_channel.py
- tests/test_model_connection_dialog.py
