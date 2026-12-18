# 模块卡 · core/genre_awareness

> 源: `core/genre_awareness.py` · 1790 行 · 卡生成于 mtime 1796631780
> 职责: 题材感知引擎 (Genre Awareness Engine) - 筱溪写作系统 1.39.01

## 入口符号（行号定位用，禁止整读源码）
- class `GenreAwareness` L485
- def `_log_suppressed` L50
- def `_detect_base_dir` L64
- def `_get_ga` L1665
- def `get_all_genre_names` L1670
- def `get_genre_default_names` L1676
- def `get_genre_default_settings` L1685
- def `normalize_genre` L1699
- def `_normalize_genre_substring` L1744
- def `_normalize_first_genre` L1754
- def `get_genre_property` L1762
- def `get_acceptance_markers_tuple` L1782
- def `get_setting_category_rules_list` L1787

## 调用方（谁 import 它）
- ai_controller_creation_helpers
- ai_controller_history_helpers
- ai_controller_routing_helpers
- chapter_generator
- context_external_injection_mixin
- hierarchical_outline_engine
- project_creation_quality_enhancer
- quality_ai_consistency_mixin
- quality_inspector
- reader_experience_optimizer
- …共 12 个

## 它依赖的 core 模块
- config
- genre_knowledge_data
- json_utils
- paths
- user_constraint_ledger

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_cliche_terms_single_source.py
- tests/test_context_knowledge_injection_integrity.py
- tests/test_genre_awareness_wiring.py
- tests/test_genre_soften_p2.py
- tests/test_genre_soften_p3.py
