# 模块卡 · core/unified_capability_bus

> 源: `core/unified_capability_bus.py` · 1749 行 · 卡生成于 mtime 1792230954
> 职责: 统一能力总线（V7.12-1）。

## 入口符号（行号定位用，禁止整读源码）
- class `Capability` L106
- class `CapabilityInvocation` L160
- class `CapabilityChain` L192
- class `CapabilityProvider` L220
- class `UnifiedCapabilityBus` L247
- def `get_capability_bus` L1675
- def `reset_capability_bus` L1690
- def `register_capability` L1701
- def `discover_capabilities` L1706
- def `invoke_capability` L1717
- def `compose_chain` L1728
- def `execute_chain` L1739
- def `get_bus_status` L1747

## 调用方（谁 import 它）
- ai_self_upgrade_engine

## 它依赖的 core 模块
- event_emit_mixin
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_p1c_capability_bus_phantom_providers.py
