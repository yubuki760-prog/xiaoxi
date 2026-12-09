# 模块卡 · core/xiaoxi_engine.registry

> 源: `core/xiaoxi_engine/registry.py` · 304 行 · 卡生成于 mtime 1796390411
> 职责: Provider 注册表：按 config.LLM_PROVIDER 真分流（E3）。

## 入口符号（行号定位用，禁止整读源码）
- class `UnknownProviderError` L14
- class `ProviderCapability` L19
- def `resolve_provider_name` L111
- def `get_provider_capability` L117
- def `configured_provider_name` L130
- def `_config_text` L141
- def `_missing_keys_problem` L146
- def `_missing_any_of_problem` L155
- def `_unknown_provider_problem` L168
- def `_validate_openai_compat` L177
- def `_validate_ollama` L194
- def `validate_provider_config` L206
- def `register_provider` L232
- def `get_provider` L237
- def `reset_providers` L260
- def `_bootstrap` L291
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- gui
- health_check
- llm_utils
- model_connection_dialog
- xiaoxi_engine

## 它依赖的 core 模块
- xiaoxi_engine.base
- xiaoxi_engine.compat_router
- xiaoxi_engine.providers.local_gguf_provider
- xiaoxi_engine.providers.local_llm_provider
- xiaoxi_engine.providers.ollama_provider
- xiaoxi_engine.providers.openai_compat_provider

## 读取的配置键
- `LLM_PROVIDER`

## 相关测试
- tests/test_arch_dep_graph.py
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_json_schema_response_format.py
- tests/test_llm_default_model_by_provider.py
