# 模块卡 · core/safe_exceptions

> 源: `core/safe_exceptions.py` · 256 行 · 卡生成于 mtime 1791969366
> 职责: 非致命异常记录工具 (V8.0 增强版)

## 入口符号（行号定位用，禁止整读源码）
- def `log_suppressed_exception` L89
- def `log_exception_info` L158
- def `log_exception_warn` L164
- def `safe_execute` L174
- def `safe_call` L222

## 调用方（谁 import 它）
- action_executor
- ai_controller
- ai_controller_helpers
- atomic_write
- capability_association_hub
- capability_registry
- chapter_generator_patch
- chapter_writing_planner
- character_relationship_graph
- character_repository
- …共 100 个

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_memory_chain_repair.py
