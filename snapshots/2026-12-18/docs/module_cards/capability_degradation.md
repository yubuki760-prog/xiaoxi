# 模块卡 · core/capability_degradation

> 源: `core/capability_degradation.py` · 898 行 · 卡生成于 mtime 1797489960
> 职责: 能力降级追踪器（Capability Degradation Tracker）

## 入口符号（行号定位用，禁止整读源码）
- class `DegradationLevel` L49
- class `DegradationCategory` L98
- class `DegradationEvent` L114
- class `CapabilityStatus` L140
- class `DegradationAlert` L163
- class `CapabilityDegradationTracker` L191
- def `get_degradation_tracker` L875
- def `track_degradation` L880
- def `track_recovery` L889
- def `is_capability_degraded` L894

## 调用方（谁 import 它）
- ai_controller_cdt
- fallback_layer
- llm_cascade

## 它依赖的 core 模块
- log_compat
- safe_utils
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_b2c_migration_sites.py
- tests/test_capability_degradation_alerts.py
- tests/test_capability_degradation_input_resilience.py
- tests/test_legacy_ai_controller_cdt.py
