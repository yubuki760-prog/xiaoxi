# 模块卡 · core/setting_version_tracker

> 源: `core/setting_version_tracker.py` · 2993 行 · 卡生成于 mtime 1797319888
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ChangeType` L48
- class `ChangeSeverity` L73
- class `SettingVersion` L107
- class `ChangeRecord` L183
- class `VersionDiff` L217
- class `SettingEvolution` L274
- class `SettingVersionTracker` L461
- def `_deep_diff_dict` L338
- def `_infer_severity_from_diff` L436
- def `_format_timestamp` L442
- def `_safe_divide` L446
- def `get_tracker` L2973

## 调用方（谁 import 它）
- ai_controller_demand_actions_mixin
- quality_dimension_scoring_mixin
- setting_card_manager

## 它依赖的 core 模块
- event_bus
- log_bridge
- paths
- safe_utils
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_event_bus_unification.py
- tests/test_setting_mutation_field_delete.py
- tests/test_setting_mutation_real_handler.py
