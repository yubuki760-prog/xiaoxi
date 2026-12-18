# 模块卡 · core/xiaoxi_engine.pipeline.local_llm_server

> 源: `core/xiaoxi_engine/pipeline/local_llm_server.py` · 486 行 · 卡生成于 mtime 1797404891
> 职责: 本地推理服务管理器：自动启动/停止本地 LLM 推理服务（零手动操作）。

## 入口符号（行号定位用，禁止整读源码）
- class `LocalLLMServer` L52
- def `is_local_host` L33
- def `discover_local_models` L475
- def `_scan_manifest_tags` L484

## 调用方（谁 import 它）
- config
- xiaoxi_engine.providers.local_llm_provider
- xiaoxi_engine.providers.openai_compat_provider

## 它依赖的 core 模块
- fallback_trace
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_arch_dep_graph.py
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_intent_provider_failure.py
- tests/test_json_schema_response_format.py
