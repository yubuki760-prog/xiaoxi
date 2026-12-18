# 模块卡 · core/event_bus_bridge

> 源: `core/event_bus_bridge.py` · 188 行 · 卡生成于 mtime 1797083190
> 职责: 事件总线统一桥（Event Bus Unification Bridge）。

## 入口符号（行号定位用，禁止整读源码）
- class `BridgeGuard` L96
- def `json_safe_event_value` L72
- def `is_bridging` L91
- def `_enhanced_bus_if_exists` L114
- def `_basic_bus_if_exists` L127
- def `forward_to_enhanced` L145
- def `forward_to_basic` L167

## 调用方（谁 import 它）
- event_bus

## 它依赖的 core 模块
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_event_bus_unification.py
