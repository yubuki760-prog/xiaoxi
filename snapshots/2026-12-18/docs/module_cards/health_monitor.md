# 模块卡 · core/health_monitor

> 源: `core/health_monitor.py` · 989 行 · 卡生成于 mtime 1797492702
> 职责: 健康监控系统 - 筱溪写作系统 V3.1.0

## 入口符号（行号定位用，禁止整读源码）
- class `HealthStatus` L69
- class `HealthCheckType` L87
- class `HealthCheckResult` L130
- class `HealthSnapshot` L178
- class `HealthCheck` L199
- class `SystemHealthCheck` L249
- class `MemoryHealthCheck` L319
- class `CPUHealthCheck` L383
- class `DiskHealthCheck` L447
- class `ProcessHealthCheck` L532
- class `HealthMonitor` L611
- class `_GlobalHealthMonitorProxy` L981
- def `_finite_number` L105
- def `_clamp_score` L113
- def `_parse_enum` L118
- def `get_health_monitor` L938
- def `reset_health_monitor` L965
- def `_get_global_health_monitor` L976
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
- tests/test_health_monitor_input_resilience.py
