# 模块卡 · core/setting_unified_repository

> 源: `core/setting_unified_repository.py` · 1137 行 · 卡生成于 mtime 1797484220
> 职责: 设定统一仓库（SettingUnifiedRepository）

## 入口符号（行号定位用，禁止整读源码）
- class `SettingServicePlugin` L102
- class `_ValidationInstanceMixin` L163
- class `SettingUnifiedRepository` L236
- def `get_setting_repository` L1130

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- tests.test_p2_front_stage
- unified_outline_pipeline

## 它依赖的 core 模块
- atomic_write
- fallback_trace
- log_compat
- setting_repository_card_mixin
- setting_repository_governance_mixin
- setting_repository_import_mixin
- setting_repository_models
- setting_repository_relation_mixin
- setting_repository_self_heal_mixin
- setting_repository_storage_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_sites_b2bii.py
- tests/test_card_processor_wiring.py
- tests/test_extreme_boundary_stress.py
- tests/test_setting_extension_persistence.py
- tests/test_setting_hierarchy_roundtrip.py
