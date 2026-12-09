# 模块卡 · core/capability_registry

> 源: `core/capability_registry.py` · 875 行 · 卡生成于 mtime 1796479497
> 职责: 能力注册中心 - 筱溪写作系统 V3.1.0

## 入口符号（行号定位用，禁止整读源码）
- class `CapabilityStatus` L34
- class `CapabilityPriority` L45
- class `CapabilityInfo` L55
- class `Capability` L114
- class `CapabilityRegistry` L216
- def `get_capability_registry` L845
- def `global_registry` L870

## 调用方（谁 import 它）
- __init__
- ai_controller_component_init_mixin
- patch_receiver

## 它依赖的 core 模块
- event_bus
- log_compat
- safe_exceptions
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_startup_assembly_contract.py
