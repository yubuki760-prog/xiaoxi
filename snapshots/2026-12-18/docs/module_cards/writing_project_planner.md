# 模块卡 · core/writing_project_planner

> 源: `core/writing_project_planner.py` · 609 行 · 卡生成于 mtime 1797434317
> 职责: 写作项目规划器（Writing Project Planner）

## 入口符号（行号定位用，禁止整读源码）
- class `AttributeDict` L37
- class `WritingPlanner` L391
- def `_detect_genre` L182
- def `_detect_word_count` L200
- def `_detect_volumes_and_chapters` L226
- def `_is_valid_person_name` L249
- def `_extract_character` L272
- def `_extract_plot_hint` L299
- def `_empty_writing_signal` L319
- def `_extract_creation_clauses` L326
- def `_detect_explicit_matches` L337
- def `_resolve_signal_strength` L352
- def `_preview_sections` L371
- def `get_planner` L600

## 调用方（谁 import 它）
- ai_controller_routing_helpers

## 它依赖的 core 模块
- safe_utils
- writing_project_planner_support

## 读取的配置键
- （无）

## 相关测试
- tests/test_intent_nonimperative_guard.py
- tests/test_writing_project_planner_input_resilience.py
