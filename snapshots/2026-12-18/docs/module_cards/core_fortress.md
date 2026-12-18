# 模块卡 · core/core_fortress

> 源: `core/core_fortress.py` · 938 行 · 卡生成于 mtime 1797520649
> 职责: 🏰 CoreFortress - 核心文件堡垒防护系统 (V1.0)

## 入口符号（行号定位用，禁止整读源码）
- class `ThreatLevel` L39
- class `ProtectionAction` L48
- class `FileFingerprint` L60
- class `IntegrityReport` L98
- class `CoreFortress` L130
- def `get_core_fortress` L868
- def `startup_protection_check` L873

## 调用方（谁 import 它）
- __init__
- ai_controller_component_init_mixin

## 它依赖的 core 模块
- fallback_trace

## 读取的配置键
- （无）

## 相关测试
- tests/test_core_fortress_baseline_isolation.py
- tests/test_core_fortress_snapshot.py
- tests/test_core_fortress_snapshot_race.py
- test_50w/test_45_governance_engines.py
- test_50w/test_core_fortress.py
