# 模块卡 · core/xiaoxi_engine.pipeline.local_llm_server

> 源: `core/xiaoxi_engine/pipeline/local_llm_server.py` · 464 行 · 卡生成于 mtime 1796626325
> 职责: 本地推理服务管理器：自动启动/停止本地 LLM 推理服务（零手动操作）。

## 入口符号（行号定位用，禁止整读源码）
- class `LocalLLMServer` L51
- def `is_local_host` L32
- def `discover_local_models` L453
- def `_scan_manifest_tags` L462

## 调用方（谁 import 它）
- config
- xiaoxi_engine.compat_router
- xiaoxi_engine.providers.local_llm_provider
- xiaoxi_engine.providers.openai_compat_provider

## 它依赖的 core 模块
- fallback_trace

## 读取的配置键
- （无）

## 相关测试
- tests/test_arch_dep_graph.py
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_json_schema_response_format.py
- tests/test_llm_default_model_by_provider.py
