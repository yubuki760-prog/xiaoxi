# 模块卡 · core/xiaoxi_engine.providers._openai_protocol

> 源: `core/xiaoxi_engine/providers/_openai_protocol.py` · 91 行 · 卡生成于 mtime 1796041808
> 职责: OpenAI 兼容协议公共 helper（本地/云端 provider 共享，去重 R0801）。

## 入口符号（行号定位用，禁止整读源码）
- def `build_chat_payload` L18
- def `parse_raw_json` L53
- def `http_error_result` L61
- def `get_first_message` L77

## 调用方（谁 import 它）
- xiaoxi_engine.providers.local_llm_provider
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
