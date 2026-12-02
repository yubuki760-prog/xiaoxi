# 模块卡 · core/capability_degradation

> 源: `core/capability_degradation.py` · 865 行 · 卡生成于 mtime 1792394513
> 职责: 能力降级追踪器（Capability Degradation Tracker）

## 入口符号（行号定位用，禁止整读源码）
- class `DegradationLevel` L44
- class `DegradationCategory` L92
- class `DegradationEvent` L108
- class `CapabilityStatus` L134
- class `DegradationAlert` L157
- class `CapabilityDegradationTracker` L185
- def `get_degradation_tracker` L842
- def `track_degradation` L847
- def `track_recovery` L856
- def `is_capability_degraded` L861

## 调用方（谁 import 它）
- ai_controller_cdt
- fallback_layer
- llm_cascade

## 它依赖的 core 模块
- log_compat
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_b2c_migration_sites.py
