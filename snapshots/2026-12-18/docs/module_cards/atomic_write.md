# 模块卡 · core/atomic_write

> 源: `core/atomic_write.py` · 80 行 · 卡生成于 mtime 1796578323
> 职责: 🌟 C1 批2a：原子写 JSON 共享实现（DRY 提取自 6 处 _atomic_write_json 重复块）。

## 入口符号（行号定位用，禁止整读源码）
- def `_write_fallback` L28
- def `write_json_atomic` L52
- def `write_json_atomic_or_raise` L60
- def `write_json_atomic_logged` L72

## 调用方（谁 import 它）
- configurable_parameters
- context_builder
- deep_lore_expander
- hierarchical_outline_engine
- interruption_handler
- lore_revelation_manager
- outline_project_paths_mixin
- outline_stub
- preference_learner
- project_persistence_manager
- …共 28 个

## 它依赖的 core 模块
- safe_exceptions
- safe_io
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_c1_atomic_write_sites_b2bii.py
- tests/test_extreme_boundary_stress.py
- tests/test_setting_identity_archive_persistence.py
- tests/test_setting_mutation_persistence.py
