# 模块卡 · core/xiaoxi_engine.providers._openai_protocol

> 源: `core/xiaoxi_engine/providers/_openai_protocol.py` · 191 行 · 卡生成于 mtime 1797413613
> 职责: OpenAI 兼容协议公共 helper（本地/云端 provider 共享，去重 R0801）。

## 入口符号（行号定位用，禁止整读源码）
- def `build_chat_payload` L19
- def `parse_raw_json` L54
- def `http_error_result` L64
- def `_usage_int` L83
- def `extract_usage` L95
- def `_text_part` L114
- def `_valid_text_parts` L121
- def `_content_error` L133
- def `chat_response_error` L144
- def `message_content` L160
- def `get_first_message` L177

## 调用方（谁 import 它）
- xiaoxi_engine.providers.local_gguf_provider
- xiaoxi_engine.providers.local_llm_provider
- xiaoxi_engine.providers.openai_compat_provider

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_arch_dep_graph.py
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_intent_provider_failure.py
- tests/test_json_schema_response_format.py
