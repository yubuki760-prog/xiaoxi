# 模块卡 · core/setting_protection_guard

> 源: `core/setting_protection_guard.py` · 2501 行 · 卡生成于 mtime 1792345345
> 职责: setting_protection_guard.py

## 入口符号（行号定位用，禁止整读源码）
- class `ProtectionLevel` L85
- class `SettingChangeType` L125
- class `ViolationSeverity` L153
- class `SettingSnapshot` L192
- class `ChangeDetection` L269
- class `SettingDiff` L342
- class `ProtectionReport` L429
- class `SettingProtectionGuard` L540
- def `get_guard` L2420
- def `capture_snapshot` L2438
- def `validate_revision` L2444
- def `set_level` L2450
- def `get_level` L2455

## 调用方（谁 import 它）
- （无）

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
