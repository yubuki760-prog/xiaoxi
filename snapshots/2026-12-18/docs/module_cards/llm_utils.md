# 模块卡 · core/llm_utils

> 源: `core/llm_utils.py` · 282 行 · 卡生成于 mtime 1796792809
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `RetryPolicy` L93
- class `ConcurrentCaller` L112
- def `extract_json_from_text` L32
- def `_is_ollama_available` L41
- def `is_valid_json` L59
- def `ensure_json_response` L68
- def `_json_request` L141
- def `_repair_json_response` L155
- def `_json_retry_exhausted` L189
- def `call_ollama_json` L197
- def `_synthesize_json_fallback` L254
- def `llm_call` L258
- def `validate_against_schema` L271

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- ai_self_upgrade_engine
- chapter_accepted_fact_effects
- chapter_accepted_summary
- chapter_generation_pipeline_mixin
- chapter_state_lifecycle_mixin
- context_builder
- enhanced_outline_generator
- hierarchical_outline_engine
- native_engine_experience_optimizer
- …共 23 个

## 它依赖的 core 模块
- config
- json_utils
- safe_exceptions
- xiaoxi_engine.registry

## 读取的配置键
- （无）

## 相关测试
- tests/test_character_timeline_verify.py
- tests/test_direction_radar_decision_wiring.py
- tests/test_fact_extraction_prompt_includes_content.py
- tests/test_historical_regression_mutex_matrix.py
- tests/test_json_schema_response_format.py
