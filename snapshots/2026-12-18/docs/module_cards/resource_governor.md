# 模块卡 · core/resource_governor

> 源: `core/resource_governor.py` · 1059 行 · 卡生成于 mtime 1797497326
> 职责: 资源治理器 - 筱溪写作系统 V3.1.0

## 入口符号（行号定位用，禁止整读源码）
- class `ResourceType` L75
- class `ResourceLimitPolicy` L86
- class `ResourceQuota` L103
- class `ResourceAllocation` L128
- class `ResourceGovernor` L150
- def `_is_nonnegative_finite` L66
- def `get_resource_governor` L936
- def `global_resource_governor` L960
- def `reset_resource_governor` L969
- def `with_resource_limit` L981
- def `with_concurrency_limit` L1022

## 调用方（谁 import 它）
- __init__
- writing_intelligence_hub

## 它依赖的 core 模块
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_resource_governor_input_resilience.py
