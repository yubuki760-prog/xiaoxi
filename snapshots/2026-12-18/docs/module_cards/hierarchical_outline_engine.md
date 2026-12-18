# 模块卡 · core/hierarchical_outline_engine

> 源: `core/hierarchical_outline_engine.py` · 2228 行 · 卡生成于 mtime 1796899020
> 职责: 三级级联大纲引擎（Hierarchical Outline Engine）

## 入口符号（行号定位用，禁止整读源码）
- class `HierarchicalOutlineOrchestrator` L451
- def `_safe_import_llm_utils` L73
- def `_safe_import_fallback_layer` L83
- def `_safe_import_genre_awareness` L111
- def `_safe_int` L193
- def `_atomic_write_json` L226
- def `_calculate_volume_count` L234
- def `resolve_volume_count` L255
- def `_get_genre_complexity` L258
- def `_validate_required_fields` L276
- def `build_master_outline_schema` L296
- def `build_volume_outline_schema` L363
- def `build_chapter_outline_schema` L411
- def `generate_outline_simple` L2166
- def `_build_minimal_constraint_packet` L2191
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- outline_generation_orchestration_mixin

## 它依赖的 core 模块
- atomic_write
- fallback_layer
- genre_awareness
- llm_utils
- log_compat
- opening_reader_contract
- outline_chapter_contract
- outline_volume_policy
- safe_utils
- scene_expression_override

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_genre_soften_p4.py
- tests/test_hierarchical_outline_llm_guard.py
- tests/test_json_schema_response_format.py
