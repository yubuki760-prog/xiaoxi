# 模块卡 · core/xiaoxi_engine.providers.local_llm_provider

> 源: `core/xiaoxi_engine/providers/local_llm_provider.py` · 157 行 · 卡生成于 mtime 1797412979
> 职责: 本地 LLM Provider：启动独立 llama.cpp 服务并加载显式指定的 GGUF 模型。

## 入口符号（行号定位用，禁止整读源码）
- class `LocalLLMProvider` L23

## 调用方（谁 import 它）
- health_check
- xiaoxi_engine.registry

## 它依赖的 core 模块
- xiaoxi_engine.base
- xiaoxi_engine.pipeline.local_llm_server
- xiaoxi_engine.providers._openai_protocol

## 读取的配置键
- （无）

## 相关测试
- tests/test_arch_dep_graph.py
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_intent_provider_failure.py
- tests/test_json_schema_response_format.py
