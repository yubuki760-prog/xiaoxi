# 模块卡 · core/health_check

> 源: `core/health_check.py` · 1078 行 · 卡生成于 mtime 1791625568
> 职责: 健康检查子系统 V2 —— 多维度诊断、自动修复建议与趋势追踪。

## 入口符号（行号定位用，禁止整读源码）
- class `HealthIssue` L49
- class `HealthCheckpoint` L62
- class `HealthDimensionResult` L74
- class `HealthChecker` L90
- class `HealthCheckRegistry` L1024

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- authoritative_path_engine
- config
- ollama_service
- outline_readiness_gate
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_health_check_fix_plan_wiring.py
- tests/test_reasoning_health_fix_plan.py
