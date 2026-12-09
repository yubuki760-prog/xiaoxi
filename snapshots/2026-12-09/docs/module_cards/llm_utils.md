# 模块卡 · core/llm_utils

> 源: `core/llm_utils.py` · 265 行 · 卡生成于 mtime 1796620754
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `RetryPolicy` L93
- class `ConcurrentCaller` L112
- def `extract_json_from_text` L32
- def `_is_ollama_available` L41
- def `is_valid_json` L59
- def `ensure_json_response` L68
- def `call_ollama_json` L141
- def `_synthesize_json_fallback` L237
- def `llm_call` L241
- def `validate_against_schema` L254

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- ai_self_upgrade_engine
- chapter_generation_pipeline_mixin
- chapter_state_lifecycle_mixin
- context_builder
- enhanced_outline_generator
- hierarchical_outline_engine
- native_engine_experience_optimizer
- opening_semantic_llm
- outline_capacity_mixin
- …共 21 个

## 它依赖的 core 模块
- config
- json_utils
- safe_exceptions
- xiaoxi_engine.registry

## 读取的配置键
- （无）

## 相关测试
- tests/test_character_timeline_verify.py
- tests/test_historical_regression_mutex_matrix.py
- tests/test_json_schema_response_format.py
- tests/test_llm_default_model_by_provider.py
- tests/test_llm_no_synthetic_array.py
