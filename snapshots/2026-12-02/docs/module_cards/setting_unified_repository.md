# 模块卡 · core/setting_unified_repository

> 源: `core/setting_unified_repository.py` · 2830 行 · 卡生成于 mtime 1796044991
> 职责: 设定统一仓库（SettingUnifiedRepository）

## 入口符号（行号定位用，禁止整读源码）
- class `SettingCardType` L66
- class `SettingStability` L138
- class `SettingProtectionLevel` L164
- class `SettingChangeType` L192
- class `SelfHealLevel` L206
- class `SettingCard` L242
- class `SettingRelationship` L292
- class `SettingVersionRecord` L321
- class `SettingChangeEvent` L352
- class `SettingServicePlugin` L370
- class `_ValidationInstanceMixin` L429
- class `SettingUnifiedRepository` L492
- def `get_setting_repository` L2823

## 调用方（谁 import 它）
- ai_controller
- tests.test_p2_front_stage
- unified_outline_pipeline

## 它依赖的 core 模块
- atomic_write
- fallback_trace
- log_compat
- validation

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_card_processor_wiring.py
- tests/test_extreme_boundary_stress.py
- core/tests/test_p2_front_stage.py
