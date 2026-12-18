# 模块卡 · core/json_utils

> 源: `core/json_utils.py` · 317 行 · 卡生成于 mtime 1797267097
> 职责: JSON 工具模块 (V8.0)

## 入口符号（行号定位用，禁止整读源码）
- def `_strip_outer_code_fence` L23
- def `_is_trailing_comma` L29
- def `_remove_trailing_commas` L36
- def `_advance_json_scan` L61
- def `_balanced_json_candidate` L69
- def `_parse_json_fragment` L92
- def `_extract_balanced_json` L99
- def `_direct_json_candidates` L107
- def `_repair_json_text` L116
- def `extract_json_from_text` L129
- def `safe_json_loads` L179
- def `ensure_dict` L193
- def `ensure_list` L208
- def `robust_extract_json` L223
- def `validate_json_structure` L231
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_runtime_mixin
- chapter_card_manager
- chapter_generation_quality_mixin
- chapter_writing_planner
- chat_application_service
- creative_adaptive_engine
- deep_lore_expander
- dialog_analyzer
- dynamic_genre_adapter
- dynamic_narrative_profile
- …共 39 个

## 它依赖的 core 模块
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_json_utils_fence_preservation.py
