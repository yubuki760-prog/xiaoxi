# 模块卡 · core/event_bus_bridge

> 源: `core/event_bus_bridge.py` · 170 行 · 卡生成于 mtime 1796103735
> 职责: 事件总线统一桥（Event Bus Unification Bridge）。

## 入口符号（行号定位用，禁止整读源码）
- class `BridgeGuard` L78
- def `is_bridging` L73
- def `_enhanced_bus_if_exists` L96
- def `_basic_bus_if_exists` L109
- def `forward_to_enhanced` L127
- def `forward_to_basic` L149

## 调用方（谁 import 它）
- enhanced_event_bus
- event_bus

## 它依赖的 core 模块
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_event_bus_unification.py
