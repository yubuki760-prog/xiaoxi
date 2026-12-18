# 模块卡 · core/project_creation_quality_enhancer

> 源: `core/project_creation_quality_enhancer.py` · 919 行 · 卡生成于 mtime 1797512600
> 职责: 🌟 V19.2-QUALITY 项目创建质量增强模块

## 入口符号（行号定位用，禁止整读源码）
- def `_call_llm_safe` L25
- def `_genre_description` L59
- def `_parse_titles` L77
- def `generate_quality_book_title` L96
- def `_get_fallback_titles` L142
- def `generate_quality_protagonist_name` L150
- def `_safe_plan_count` L208
- def `_clean_row_fields` L217
- def `_row_has_content` L223
- def `_normalize_volume_number` L227
- def `_valid_llm_rows` L234
- def `_merge_plan_rows` L254
- def `generate_concrete_volume_plan` L266
- def `_fallback_volume_skeleton` L329
- def `_get_fallback_volume_plan` L349
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_creation_helpers
- project_creation_service

## 它依赖的 core 模块
- config
- genre_awareness
- spec_display_registry
- user_constraint_ledger

## 读取的配置键
- （无）

## 相关测试
- tests/test_creation_helpers_input_resilience.py
- tests/test_creation_quality_plan_resilience.py
- tests/test_genre_fallback_volume_plan.py
- tests/test_protagonist_name_cascade.py
- tests/test_title_genre_desc_wiring.py
