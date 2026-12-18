# 模块卡 · core/safe_utils

> 源: `core/safe_utils.py` · 1185 行 · 卡生成于 mtime 1797506752
> 职责: 安全工具集 — 统一收敛系统中重复出现的通用安全工具函数

## 入口符号（行号定位用，禁止整读源码）
- def `invoke_optional_factory` L47
- def `_log_suppressed_fallback` L82
- def `_bounded_digits_to_int` L91
- def `safe_int` L103
- def `safe_str` L173
- def `safe_list` L190
- def `safe_dict` L211
- def `safe_float` L227
- def `_parse_cn_chinese_integer` L263
- def `parse_cn_number` L289
- def `_parse_cn_string` L306
- def `_parse_cn_float` L330
- def `_parse_cn_scaled_number` L340
- def `atomic_write_json_strict` L366
- def `atomic_write_json` L379
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- action_executor
- ai_controller_creation_helpers
- ai_controller_intent_state_mixin
- ai_controller_outline_support
- ai_controller_runtime_mixin
- ai_controller_spec_helpers
- ai_self_upgrade_engine
- anachronism_filter
- atomic_write
- book_run
- …共 120 个

## 它依赖的 core 模块
- atomic_write_support
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_deep_path_atomic_write_resilience.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_long_form_state_reconcile.py
- tests/test_memory_chain_repair.py
