# 模块卡 · core/reader_experience_optimizer

> 源: `core/reader_experience_optimizer.py` · 2559 行 · 卡生成于 mtime 1791969366
> 职责: 读者体验优化器 - 版本 1.37.00

## 入口符号（行号定位用，禁止整读源码）
- class `ReadabilityMetrics` L203
- class `OptimizationSuggestion` L233
- class `ReaderExperienceOptimizer` L354
- def `_get_ga` L70
- def `_get_keywords` L82
- def `_split_sentences` L265
- def `_split_paragraphs` L272
- def `_split_into_lines` L278
- def `_is_dialogue_line` L284
- def `_count_dialogue_chars` L297
- def `_classify_paragraph_type` L303
- def `_clamp` L338
- def `create_reader_experience_optimizer` L2541
- def `get_reader_experience_optimizer` L2553

## 调用方（谁 import 它）
- v37_ultimate_enhancer

## 它依赖的 core 模块
- dynamic_genre_adapter
- genre_awareness
- safe_utils
- text_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_doubao_reader_opt_log_phantom.py
