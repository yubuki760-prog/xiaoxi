# 模块卡 · core/setting_evolution_engine

> 源: `core/setting_evolution_engine.py` · 1015 行 · 卡生成于 mtime 1796626784
> 职责: 设定演化引擎（Setting Evolution Engine）

## 入口符号（行号定位用，禁止整读源码）
- class `SettingStabilityLevel` L70
- class `SettingCategory` L85
- class `EvolvingSetting` L111
- class `SettingConflict` L157
- class `SettingEvolutionEngine` L174
- def `get_setting_evolution_engine` L767
- def `reset_setting_evolution_engine` L776
- def `_scan_marker_positions` L845
- def `_skip_modifiers` L878
- def `_scan_chinese_prefix` L893
- def `_is_valid_name` L907
- def `_try_name_at` L918
- def `_backtrack_name` L937
- def `_dialog_pattern_names` L958
- def `_attr_pattern_names` L984
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- quality_assurance_pipeline

## 它依赖的 core 模块
- log_compat
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_unbound_and_plot_category.py
