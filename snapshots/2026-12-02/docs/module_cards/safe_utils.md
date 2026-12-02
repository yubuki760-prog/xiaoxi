# 模块卡 · core/safe_utils

> 源: `core/safe_utils.py` · 1041 行 · 卡生成于 mtime 1796042891
> 职责: 安全工具集 — 统一收敛系统中重复出现的通用安全工具函数

## 入口符号（行号定位用，禁止整读源码）
- def `_log_suppressed_fallback` L46
- def `safe_int` L55
- def `safe_str` L123
- def `safe_list` L140
- def `safe_dict` L161
- def `safe_float` L177
- def `parse_cn_number` L213
- def `atomic_write_json` L306
- def `atomic_read_json` L359
- def `quarantine_corrupt_file` L381
- def `read_json_or_quarantine` L418
- def `safe_divide` L456
- def `clamp` L485
- def `clamp_int` L512
- def `safe_truncate` L521
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- action_executor
- ai_controller
- anachronism_filter
- atomic_write
- chapter_generator
- code_executor
- context_builder
- context_integrity_engine
- deep_context_awareness
- defensive_base
- …共 53 个

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_memory_chain_repair.py
- tests/test_p03_exec_guard.py
- core/tests/test_round5_regressions.py
