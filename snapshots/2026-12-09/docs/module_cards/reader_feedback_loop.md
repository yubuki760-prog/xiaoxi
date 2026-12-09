# 模块卡 · core/reader_feedback_loop

> 源: `core/reader_feedback_loop.py` · 352 行 · 卡生成于 mtime 1796311853
> 职责: 批C 数据反馈闭环：读者评论 JSONL 消费 + 趋势聚合 + 大纲软建议（L2）。

## 入口符号（行号定位用，禁止整读源码）
- class `FeedbackRecord` L60
- def `_record_dict_valid` L91
- def `parse_feedback_record` L98
- def `parse_feedback_line` L120
- def `load_feedback_jsonl` L132
- def `_collect_tag_stats` L145
- def `_build_signals` L158
- def `_collect_error_items` L179
- def `summarize_feedback_trends` L192
- def `_pacing_suggestions` L229
- def `_feedback_trend_suggestions` L256
- def `_error_fix_suggestions` L278
- def `build_outline_adjustment_suggestions` L294
- def `apply_suggestions_to_outline` L313
- def `feedback_signal_from` L331
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- outline_enhancement_engine
- reader_expectation_engine

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_reader_feedback_loop.py
