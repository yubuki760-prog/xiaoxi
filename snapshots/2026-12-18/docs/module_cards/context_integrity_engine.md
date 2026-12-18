# 模块卡 · core/context_integrity_engine

> 源: `core/context_integrity_engine.py` · 636 行 · 卡生成于 mtime 1797406641
> 职责: ContextIntegrityEngine (CIE) —— 上下文完整性与分级保留引擎（V1.39.10 [批次E]）

## 入口符号（行号定位用，禁止整读源码）
- class `FieldTier` L64
- class `RetentionReport` L135
- class `ContextIntegrityEngine` L197
- def `get_context_integrity_engine` L619

## 调用方（谁 import 它）
- context_knowledge_injection_mixin
- context_text_processing_mixin

## 它依赖的 core 模块
- config
- configurable_parameters
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_context_budget_resilience.py
- tests/test_memory_chain_repair.py
