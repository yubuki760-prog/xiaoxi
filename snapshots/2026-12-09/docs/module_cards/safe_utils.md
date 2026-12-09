# 模块卡 · core/safe_utils

> 源: `core/safe_utils.py` · 1112 行 · 卡生成于 mtime 1796649641
> 职责: 安全工具集 — 统一收敛系统中重复出现的通用安全工具函数

## 入口符号（行号定位用，禁止整读源码）
- def `_log_suppressed_fallback` L50
- def `safe_int` L59
- def `safe_str` L127
- def `safe_list` L144
- def `safe_dict` L165
- def `safe_float` L181
- def `_parse_cn_chinese_integer` L217
- def `parse_cn_number` L243
- def `_parse_cn_string` L260
- def `_parse_cn_float` L279
- def `_parse_cn_scaled_number` L289
- def `atomic_write_json` L307
- def `file_sha256` L363
- def `backup_file_content_addressed` L375
- def `preserve_and_quarantine` L407
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- action_executor
- ai_controller_creation_helpers
- ai_controller_intent_state_mixin
- ai_controller_outline_support
- ai_controller_runtime_mixin
- ai_controller_spec_helpers
- anachronism_filter
- atomic_write
- book_run
- book_run_adapter
- …共 87 个

## 它依赖的 core 模块
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_memory_chain_repair.py
- tests/test_p03_exec_guard.py
- core/tests/test_round5_regressions.py
