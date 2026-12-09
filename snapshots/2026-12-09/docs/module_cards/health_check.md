# 模块卡 · core/health_check

> 源: `core/health_check.py` · 1284 行 · 卡生成于 mtime 1796391215
> 职责: 健康检查子系统 V2 —— 多维度诊断、自动修复建议与趋势追踪。

## 入口符号（行号定位用，禁止整读源码）
- class `HealthIssue` L49
- class `HealthCheckpoint` L62
- class `HealthDimensionResult` L74
- class `HealthChecker` L100
- class `HealthCheckRegistry` L1230
- def `_gguf_dependency_available` L85

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- authoritative_path_engine
- config
- ollama_service
- outline_readiness_gate
- safe_io
- xiaoxi_engine.providers.local_llm_provider
- xiaoxi_engine.registry

## 读取的配置键
- `LOCAL_GGUF_MODEL_PATH`
- `LOCAL_LLM_BASE_URL`
- `LOCAL_LLM_PORT`
- `OPENAI_API_KEY`
- `OPENAI_BASE_URL`

## 相关测试
- tests/test_health_check_fix_plan_wiring.py
- tests/test_reasoning_health_fix_plan.py
- tests/test_task13_provider_health.py
- tests/test_task6_executor_quality.py
- tests/test_task6_review_p0.py
