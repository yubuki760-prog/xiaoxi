# 模块卡 · core/atomic_write

> 源: `core/atomic_write.py` · 77 行 · 卡生成于 mtime 1792331452
> 职责: 🌟 C1 批2a：原子写 JSON 共享实现（DRY 提取自 6 处 _atomic_write_json 重复块）。

## 入口符号（行号定位用，禁止整读源码）
- def `_write_fallback` L26
- def `write_json_atomic` L49
- def `write_json_atomic_or_raise` L57
- def `write_json_atomic_logged` L69

## 调用方（谁 import 它）
- context_builder
- deep_lore_expander
- hierarchical_outline_engine
- interruption_handler
- lore_revelation_manager
- outline_manager
- outline_stub
- preference_learner
- project_persistence_manager
- reasoning_engine
- …共 19 个

## 它依赖的 core 模块
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_extreme_boundary_stress.py
- core/tests/test_round5_regressions.py
