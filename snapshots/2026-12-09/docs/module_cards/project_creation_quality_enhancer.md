# 模块卡 · core/project_creation_quality_enhancer

> 源: `core/project_creation_quality_enhancer.py` · 845 行 · 卡生成于 mtime 1796215059
> 职责: 🌟 V19.2-QUALITY 项目创建质量增强模块

## 入口符号（行号定位用，禁止整读源码）
- def `_call_llm_safe` L25
- def `generate_quality_book_title` L37
- def `_get_fallback_titles` L135
- def `generate_quality_protagonist_name` L143
- def `generate_concrete_volume_plan` L201
- def `_fallback_volume_skeleton` L261
- def `_get_fallback_volume_plan` L281
- def `generate_concrete_factions` L294
- def `_get_fallback_factions` L343
- def `enhance_spec_with_quality_content` L364
- def `_match_first_prohibition` L445
- def `_match_all_prohibitions` L453
- def `_resolve_user_prohibitions` L462
- def `_inject_all_user_constraints` L482
- def `_parse_volume_words_from_prompt` L499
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
- tests/test_genre_fallback_volume_plan.py
- tests/test_protagonist_name_cascade.py
- tests/test_title_genre_desc_wiring.py
