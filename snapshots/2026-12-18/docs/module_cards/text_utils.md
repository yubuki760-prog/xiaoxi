# 模块卡 · core/text_utils

> 源: `core/text_utils.py` · 328 行 · 卡生成于 mtime 1797270889
> 职责: 文本处理工具集 —— NLP 增强版。

## 入口符号（行号定位用，禁止整读源码）
- def `count_chinese_chars` L17
- def `safe_word_count` L24
- def `safe_divide` L34
- def `clamp` L49
- def `calculate_text_statistics` L67
- def `split_sentences` L97
- def `split_paragraphs` L112
- def `extract_keywords` L132
- def `extract_summary` L162
- def `jaccard_similarity` L194
- def `cosine_similarity_vectors` L205
- def `cosine_similarity_text` L219
- def `_tokenize_for_similarity` L224
- def `_text_to_vector` L232
- def `estimate_reading_time` L242
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- __init__
- book_final_audit
- dynamic_style_evolution
- reader_engagement_estimation_mixin
- reader_engagement_simulator
- reader_engagement_text_helpers
- reader_experience_optimizer
- self_cognition_navigator
- system_health_monitor
- training

## 它依赖的 core 模块
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_text_paragraph_splitting.py
