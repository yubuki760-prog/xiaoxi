# 模块卡 · core/ollama_service

> 源: `core/ollama_service.py` · 101 行 · 卡生成于 mtime 1796738694
> 职责: Ollama 服务控制兼容壳：永久禁止启动服务、拉取模型或发起推理 API。

## 入口符号（行号定位用，禁止整读源码）
- class `ModelInfo` L17
- class `ServiceHealth` L29
- class `RequestMetrics` L34
- class `OllamaServiceManager` L55
- def `_unsupported` L42
- def `is_ollama_online` L46
- def `get_ollama_manager` L92

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_no_ollama_inference_redline.py
- tests/test_task13_provider_health.py
