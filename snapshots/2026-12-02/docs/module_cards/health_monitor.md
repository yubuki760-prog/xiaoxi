# 模块卡 · core/health_monitor

> 源: `core/health_monitor.py` · 922 行 · 卡生成于 mtime 1796042891
> 职责: 健康监控系统 - 筱溪写作系统 V3.1.0

## 入口符号（行号定位用，禁止整读源码）
- class `HealthStatus` L60
- class `HealthCheckType` L76
- class `HealthCheckResult` L94
- class `HealthSnapshot` L134
- class `HealthCheck` L155
- class `SystemHealthCheck` L205
- class `MemoryHealthCheck` L275
- class `CPUHealthCheck` L339
- class `DiskHealthCheck` L403
- class `ProcessHealthCheck` L488
- class `HealthMonitor` L567
- class `_GlobalHealthMonitorProxy` L914
- def `get_health_monitor` L871
- def `reset_health_monitor` L898
- def `_get_global_health_monitor` L909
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
