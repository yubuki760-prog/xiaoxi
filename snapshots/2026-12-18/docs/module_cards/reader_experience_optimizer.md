# 模块卡 · core/reader_experience_optimizer

> 源: `core/reader_experience_optimizer.py` · 2723 行 · 卡生成于 mtime 1796624866
> 职责: 读者体验优化器 - 版本 1.37.00

## 入口符号（行号定位用，禁止整读源码）
- class `ReadabilityMetrics` L195
- class `OptimizationSuggestion` L225
- class `ReaderExperienceOptimizer` L357
- def `_get_ga` L62
- def `_get_keywords` L74
- def `_split_sentences` L257
- def `_split_paragraphs` L264
- def `_split_into_lines` L270
- def `_is_dialogue_line` L276
- def `_count_dialogue_chars` L289
- def `_classify_paragraph_type` L295
- def `_paragraph_keyword_counts` L319
- def `_paragraph_is_descriptive` L332
- def `_clamp` L341
- def `create_reader_experience_optimizer` L2705
- def `get_reader_experience_optimizer` L2717
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- v37_ultimate_enhancer

## 它依赖的 core 模块
- genre_awareness
- safe_utils
- text_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_doubao_reader_opt_log_phantom.py
- tests/test_genre_soften_p4.py
