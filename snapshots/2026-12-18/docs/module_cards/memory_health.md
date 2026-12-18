# 模块卡 · core/memory_health

> 源: `core/memory_health.py` · 174 行 · 卡生成于 mtime 1796839559
> 职责: 记忆健康信号汇总器（轻量、零重依赖）。

## 入口符号（行号定位用，禁止整读源码）
- class `MemoryHealth` L36
- def `warn_if_empty_but_expected` L143
- def `get_memory_health` L169

## 调用方（谁 import 它）
- chapter_generator
- context_builder
- vector_memory

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_memory_health_safety.py
- tests/test_memory_chain_repair.py
