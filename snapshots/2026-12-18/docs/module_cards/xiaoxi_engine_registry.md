# 模块卡 · core/xiaoxi_engine.registry

> 源: `core/xiaoxi_engine/registry.py` · 287 行 · 卡生成于 mtime 1796739870
> 职责: Provider 注册表：按 config.LLM_PROVIDER 真分流（E3）。

## 入口符号（行号定位用，禁止整读源码）
- class `UnknownProviderError` L14
- class `ProviderCapability` L19
- def `resolve_provider_name` L103
- def `get_provider_capability` L109
- def `configured_provider_name` L122
- def `_config_text` L133
- def `_missing_keys_problem` L138
- def `_missing_any_of_problem` L147
- def `_unknown_provider_problem` L160
- def `_validate_openai_compat` L169
- def `validate_provider_config` L186
- def `register_provider` L217
- def `get_provider` L222
- def `reset_providers` L245
- def `_bootstrap` L276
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
- xiaoxi_engine.providers.openai_compat_provider

## 读取的配置键
- `LLM_PROVIDER`

## 相关测试
- tests/test_arch_dep_graph.py
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_intent_provider_failure.py
- tests/test_json_schema_response_format.py
