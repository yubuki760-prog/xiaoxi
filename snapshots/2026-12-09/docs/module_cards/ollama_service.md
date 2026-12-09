# 模块卡 · core/ollama_service

> 源: `core/ollama_service.py` · 915 行 · 卡生成于 mtime 1796278807
> 职责: Ollama 服务管理子系统 V2 —— 全生命周期管理、健康监控与自动恢复。

## 入口符号（行号定位用，禁止整读源码）
- class `ModelInfo` L231
- class `ServiceHealth` L245
- class `RequestMetrics` L258
- class `OllamaServiceManager` L273
- def `find_ollama_executable` L64
- def `is_ollama_online` L142
- def `start_ollama_service` L158
- def `get_ollama_manager` L803
- def `ensure_model_available` L832

## 调用方（谁 import 它）
- health_check
- xiaoxi_engine.compat_router

## 它依赖的 core 模块
- config

## 读取的配置键
- （无）

## 相关测试
- tests/test_task13_provider_health.py
