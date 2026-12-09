# 模块卡 · core/self_healing

> 源: `core/self_healing.py` · 1260 行 · 卡生成于 mtime 1796098138
> 职责: 自愈引擎 - 筱溪写作系统 1.39.01

## 入口符号（行号定位用，禁止整读源码）
- class `RecoveryStrategy` L67
- class `RecoveryResult` L80
- class `RecoveryAction` L90
- class `RecoveryHandler` L120
- class `ComponentRestartHandler` L155
- class `ResourceCleanupHandler` L183
- class `RetryHandler` L227
- class `TimelinessIssue` L276
- class `TimelinessChecker` L305
- class `TimelinessFixHandler` L677
- class `SelfHealingEngine` L724
- def `get_self_healing_engine` L1208
- def `global_self_healing_engine` L1224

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
