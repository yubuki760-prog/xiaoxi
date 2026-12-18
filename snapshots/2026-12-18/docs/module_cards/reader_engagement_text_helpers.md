# 模块卡 · core/reader_engagement_text_helpers

> 源: `core/reader_engagement_text_helpers.py` · 110 行 · 卡生成于 mtime 1797436392
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- def `_current_timestamp` L16
- def `_content_text` L21
- def `_segment_rows` L25
- def `_chapter_number` L31
- def `_finite_non_negative` L37
- def `_length_fatigue` L47
- def `_segment_entropy_factor` L51
- def `_split_into_segments` L61
- def `_preview_text` L78
- def `_count_keyword_hits` L87
- def `_estimate_severity` L99
- def `_random_variation` L107

## 调用方（谁 import 它）
- reader_engagement_estimation_mixin
- reader_engagement_simulator

## 它依赖的 core 模块
- reader_engagement_constants
- text_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_reader_engagement_input_resilience.py
- tests/test_reader_engagement_resilience.py
