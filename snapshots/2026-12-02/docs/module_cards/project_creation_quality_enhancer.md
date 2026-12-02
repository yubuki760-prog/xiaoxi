# 模块卡 · core/project_creation_quality_enhancer

> 源: `core/project_creation_quality_enhancer.py` · 786 行 · 卡生成于 mtime 1792219453
> 职责: 🌟 V19.2-QUALITY 项目创建质量增强模块

## 入口符号（行号定位用，禁止整读源码）
- def `_call_llm_safe` L25
- def `generate_quality_book_title` L37
- def `_get_fallback_titles` L124
- def `generate_quality_protagonist_name` L132
- def `generate_concrete_volume_plan` L190
- def `_get_fallback_volume_plan` L250
- def `generate_concrete_factions` L268
- def `_get_fallback_factions` L317
- def `enhance_spec_with_quality_content` L328
- def `_match_first_prohibition` L409
- def `_match_all_prohibitions` L417
- def `_resolve_user_prohibitions` L426
- def `_inject_all_user_constraints` L446
- def `_parse_volume_words_from_prompt` L463
- def `_infer_total_volumes` L484
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- config
- genre_awareness
- spec_display_registry
- user_constraint_ledger

## 读取的配置键
- （无）

## 相关测试
- tests/test_title_genre_desc_wiring.py
