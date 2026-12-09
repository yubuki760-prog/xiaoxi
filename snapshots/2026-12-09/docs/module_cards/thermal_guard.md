# 模块卡 · core/thermal_guard

> 源: `core/thermal_guard.py` · 293 行 · 卡生成于 mtime 1791631521
> 职责: thermal_guard.py —— 智能温控保护模块（存根实现）

## 入口符号（行号定位用，禁止整读源码）
- class `ThermalGuard` L54
- def `get_thermal_guard` L36

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- ai_controller_intent_state_mixin
- ai_controller_routing_helpers
- self_cognition_navigator
- self_evolution_engine

## 它依赖的 core 模块
- fallback_trace

## 读取的配置键
- `ENABLE_THERMAL_PROTECTION`
- `THERMAL_CAUTION_TEMP`
- `THERMAL_CHECK_INTERVAL`
- `THERMAL_CRITICAL_TEMP`
- `THERMAL_RECOVERY_TEMP`
- `THERMAL_THROTTLE_TEMP`

## 相关测试
- tests/test_full_feature_implementation_matrix.py
