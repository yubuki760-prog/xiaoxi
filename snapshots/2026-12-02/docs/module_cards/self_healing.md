# 模块卡 · core/self_healing

> 源: `core/self_healing.py` · 1257 行 · 卡生成于 mtime 1796042508
> 职责: 自愈引擎 - 筱溪写作系统 1.39.01

## 入口符号（行号定位用，禁止整读源码）
- class `RecoveryStrategy` L64
- class `RecoveryResult` L77
- class `RecoveryAction` L87
- class `RecoveryHandler` L117
- class `ComponentRestartHandler` L152
- class `ResourceCleanupHandler` L180
- class `RetryHandler` L224
- class `TimelinessIssue` L273
- class `TimelinessChecker` L302
- class `TimelinessFixHandler` L674
- class `SelfHealingEngine` L721
- def `get_self_healing_engine` L1205
- def `global_self_healing_engine` L1221

## 调用方（谁 import 它）
- __init__
- writing_intelligence_hub

## 它依赖的 core 模块
- enhanced_event_bus
- event_bus
- health_monitor
- safe_exceptions
- singleton_mixin
- version_registry

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_doubao_healing_snapshot_checks_phantom.py
