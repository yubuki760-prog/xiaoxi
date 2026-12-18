# 模块卡 · core/unified_capability_bus

> 源: `core/unified_capability_bus.py` · 1754 行 · 卡生成于 mtime 1797314045
> 职责: 统一能力总线（V7.12-1）。

## 入口符号（行号定位用，禁止整读源码）
- class `Capability` L106
- class `CapabilityInvocation` L160
- class `CapabilityChain` L192
- class `CapabilityProvider` L220
- class `UnifiedCapabilityBus` L247
- def `get_capability_bus` L1680
- def `reset_capability_bus` L1695
- def `register_capability` L1706
- def `discover_capabilities` L1711
- def `invoke_capability` L1722
- def `compose_chain` L1733
- def `execute_chain` L1744
- def `get_bus_status` L1752

## 调用方（谁 import 它）
- ai_self_upgrade_engine

## 它依赖的 core 模块
- event_emit_mixin
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_capability_chain_contract.py
- tests/test_p1c_capability_bus_phantom_providers.py
