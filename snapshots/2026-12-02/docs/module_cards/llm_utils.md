# 模块卡 · core/llm_utils

> 源: `core/llm_utils.py` · 277 行 · 卡生成于 mtime 1791839510
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `RetryPolicy` L94
- class `ConcurrentCaller` L113
- def `extract_json_from_text` L33
- def `_is_ollama_available` L42
- def `is_valid_json` L60
- def `ensure_json_response` L69
- def `_mock_large_array_response` L142
- def `call_ollama_json` L149
- def `_synthesize_json_fallback` L249
- def `llm_call` L253
- def `validate_against_schema` L266

## 调用方（谁 import 它）
- ai_controller
- ai_self_upgrade_engine
- chapter_generator
- context_builder
- enhanced_outline_generator
- hierarchical_outline_engine
- native_engine_experience_optimizer
- opening_semantic_llm
- outline_detail_filler
- outline_manager
- …共 16 个

## 它依赖的 core 模块
- config
- json_utils
- safe_exceptions
- xiaoxi_engine.registry

## 读取的配置键
- （无）

## 相关测试
- tests/test_historical_regression_mutex_matrix.py
- tests/test_json_schema_response_format.py
- tests/test_memory_chain_repair.py
- tests/test_opening_semantic_llm.py
- tests/test_semantic_llm_envelope_contract.py
