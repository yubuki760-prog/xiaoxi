# 模块卡 · core/context_builder

> 源: `core/context_builder.py` · 2663 行 · 卡生成于 mtime 1796631305
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ContextBuilder` L100
- def `_get_ga_cb` L20
- def `_atomic_write_json` L83
- def `_robust_read_json` L88

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- context_character_lines_mixin
- context_external_injection_mixin
- context_knowledge_injection_mixin

## 它依赖的 core 模块
- atomic_write
- chapter_state_store
- character_repository
- config
- configurable_parameters
- context_character_lines_mixin
- context_external_injection_mixin
- context_knowledge_injection_mixin
- context_state_bridge
- context_text_processing_mixin

## 读取的配置键
- `CHAPTERS_PER_VOLUME`
- `OUTLINE_DIR_NAME`

## 相关测试
- tests/test_context_optional_import_exception.py
- tests/test_cross_step_compatibility_matrix.py
- tests/test_extreme_boundary_stress.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_historical_regression_mutex_matrix.py
