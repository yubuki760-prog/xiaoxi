# 模块卡 · core/unified_outline_pipeline

> 源: `core/unified_outline_pipeline.py` · 716 行 · 卡生成于 mtime 1797438959
> 职责: 统一大纲流水线（UnifiedOutlinePipeline）

## 入口符号（行号定位用，禁止整读源码）
- class `UnifiedOutlinePipeline` L143
- def `is_valid_state_transition` L130
- def `get_outline_pipeline` L709

## 调用方（谁 import 它）
- ai_controller_component_init_mixin

## 它依赖的 core 模块
- atomic_write
- log_compat
- safe_utils
- setting_unified_repository
- unified_outline_chapter_mixin
- unified_outline_compat_mixin
- unified_outline_crud_mixin
- unified_outline_generation_mixin
- unified_outline_governance_mixin
- unified_outline_models

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_extended_import_cycles.py
- tests/test_extreme_boundary_stress.py
- tests/test_unified_outline_chapter_position.py
- tests/test_unified_outline_compat_import.py
