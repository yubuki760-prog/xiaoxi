# 模块卡 · core/health_monitor

> 源: `core/health_monitor.py` · 930 行 · 卡生成于 mtime 1796480922
> 职责: 健康监控系统 - 筱溪写作系统 V3.1.0

## 入口符号（行号定位用，禁止整读源码）
- class `HealthStatus` L66
- class `HealthCheckType` L82
- class `HealthCheckResult` L100
- class `HealthSnapshot` L140
- class `HealthCheck` L161
- class `SystemHealthCheck` L211
- class `MemoryHealthCheck` L281
- class `CPUHealthCheck` L345
- class `DiskHealthCheck` L409
- class `ProcessHealthCheck` L494
- class `HealthMonitor` L573
- class `_GlobalHealthMonitorProxy` L922
- def `get_health_monitor` L879
- def `reset_health_monitor` L906
- def `_get_global_health_monitor` L917
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- __init__
- self_healing
- writing_intelligence_hub

## 它依赖的 core 模块
- event_bus
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_doubao_healing_snapshot_checks_phantom.py
