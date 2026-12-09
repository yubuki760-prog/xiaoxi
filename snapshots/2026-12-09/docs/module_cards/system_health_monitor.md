# 模块卡 · core/system_health_monitor

> 源: `core/system_health_monitor.py` · 2501 行 · 卡生成于 mtime 1796480718
> 职责: 系统级健康监控器（V7.12-6）。

## 入口符号（行号定位用，禁止整读源码）
- class `AlertSeverity` L82
- class `MetricStatus` L89
- class `TrendDirection` L97
- class `HealthMetric` L110
- class `ModuleHealthRecord` L163
- class `HealthAlert` L217
- class `SystemHealthReport` L266
- class `SystemHealthMonitor` L441
- def `_utc_now_iso` L66
- def `_utc_now_timestamp` L71
- def `get_system_health_monitor` L2421
- def `quick_health_check` L2434
- def `get_module_health` L2444
- def `record_metric` L2457
- def `get_health_dashboard` L2471
- def `get_health_recommendations` L2481
- def `is_system_healthy` L2491
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine

## 它依赖的 core 模块
- config
- enhanced_self_healing
- fallback_trace
- text_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_doubao_sys_health_log_phantom.py
- tests/test_p1c_health_monitor_phantom_map.py
