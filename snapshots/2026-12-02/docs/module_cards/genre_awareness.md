# 模块卡 · core/genre_awareness

> 源: `core/genre_awareness.py` · 3277 行 · 卡生成于 mtime 1791969364
> 职责: 题材感知引擎 (Genre Awareness Engine) - 筱溪写作系统 1.39.01

## 入口符号（行号定位用，禁止整读源码）
- class `GenreAwareness` L1985
- def `_log_suppressed` L47
- def `_detect_base_dir` L61
- def `_get_ga` L3165
- def `get_all_genre_names` L3170
- def `get_genre_default_names` L3176
- def `get_genre_default_settings` L3181
- def `normalize_genre` L3186
- def `get_genre_property` L3249
- def `get_acceptance_markers_tuple` L3269
- def `get_setting_category_rules_list` L3274

## 调用方（谁 import 它）
- ai_controller
- chapter_generator
- context_builder
- hierarchical_outline_engine
- project_creation_quality_enhancer
- quality_inspector
- reader_experience_optimizer
- semantic_setting_classifier
- setting_card_manager

## 它依赖的 core 模块
- config
- json_utils
- paths
- user_constraint_ledger

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_cliche_terms_single_source.py
- tests/test_genre_awareness_wiring.py
- tests/test_quality_prompt_cliche_wiring.py
- tests/test_title_genre_desc_wiring.py
