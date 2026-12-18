# 模块卡 · core/xiaoxi_engine.providers.ollama_provider

> 源: `core/xiaoxi_engine/providers/ollama_provider.py` · 26 行 · 卡生成于 mtime 1796738694
> 职责: Ollama 推理已永久停用；仅保留韧性层复用的 OOM 判定与显式错误壳。

## 入口符号（行号定位用，禁止整读源码）
- class `OllamaProvider` L17
- def `is_oom_message` L12

## 调用方（谁 import 它）
- xiaoxi_engine.providers

## 它依赖的 core 模块
- xiaoxi_engine.base

## 读取的配置键
- （无）

## 相关测试
- tests/test_arch_dep_graph.py
- tests/test_e10_usage.py
- tests/test_e4_provider_alias.py
- tests/test_intent_provider_failure.py
- tests/test_json_schema_response_format.py
