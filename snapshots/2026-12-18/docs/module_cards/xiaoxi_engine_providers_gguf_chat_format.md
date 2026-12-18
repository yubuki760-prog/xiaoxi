# 模块卡 · core/xiaoxi_engine.providers.gguf_chat_format

> 源: `core/xiaoxi_engine/providers/gguf_chat_format.py` · 115 行 · 卡生成于 mtime 1797010498
> 职责: GGUF 对话模板（chat format）架构级自动推断 —— 本地推理单一事实源。

## 入口符号（行号定位用，禁止整读源码）
- def `resolve_chat_format` L64
- def `apply_auto_chat_format` L84

## 调用方（谁 import 它）
- xiaoxi_engine.providers.local_gguf_provider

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
