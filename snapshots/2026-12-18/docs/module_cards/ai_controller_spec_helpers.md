# 模块卡 · core/ai_controller_spec_helpers

> 源: `core/ai_controller_spec_helpers.py` · 152 行 · 卡生成于 mtime 1797325718
> 职责: AIController 规格迭代抽取/合并辅助（等价迁出）。

## 入口符号（行号定位用，禁止整读源码）
- def `_iter_organize_settings` L13
- def `_iter_merge_list_fields` L32
- def `_iter_merge_str_fields` L48
- def `_iter_fix_str_fields` L66
- def `_iter_resolve_max_iterations` L82
- def `_iter_fast_path_spec` L97

## 调用方（谁 import 它）
- ai_controller
- ai_controller_spec_extraction_mixin

## 它依赖的 core 模块
- ai_controller_history_helpers
- demand_semantic_contract
- safe_exceptions
- safe_utils
- setting_organizer

## 读取的配置键
- `QUALITY_PROFILE`

## 相关测试
- tests/test_ai_controller_helper_extraction.py
- tests/test_extraction_iteration_bounds.py
