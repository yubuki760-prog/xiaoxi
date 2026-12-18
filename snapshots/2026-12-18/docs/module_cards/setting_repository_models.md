# 模块卡 · core/setting_repository_models

> 源: `core/setting_repository_models.py` · 295 行 · 卡生成于 mtime 1796964508
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `SettingCardType` L29
- class `SettingStability` L101
- class `SettingProtectionLevel` L127
- class `SettingChangeType` L155
- class `SelfHealLevel` L169
- class `SettingCard` L201
- class `SettingRelationship` L241
- class `SettingVersionRecord` L261
- class `SettingChangeEvent` L283
- def `_legacy_dataclass_values` L11

## 调用方（谁 import 它）
- setting_repository_card_mixin
- setting_repository_governance_mixin
- setting_repository_relation_mixin
- setting_repository_self_heal_mixin
- setting_repository_storage_mixin
- setting_unified_repository

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_setting_repository_models.py
- tests/test_setting_extension_persistence.py
- tests/test_setting_relation_integrity.py
- tests/test_setting_title_index_consistency.py
