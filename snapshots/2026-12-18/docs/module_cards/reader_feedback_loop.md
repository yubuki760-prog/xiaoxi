# 模块卡 · core/reader_feedback_loop

> 源: `core/reader_feedback_loop.py` · 379 行 · 卡生成于 mtime 1796921849
> 职责: 批C 数据反馈闭环：读者评论 JSONL 消费 + 趋势聚合 + 大纲软建议（L2）。

## 入口符号（行号定位用，禁止整读源码）
- class `FeedbackRecord` L60
- def `_record_dict_valid` L91
- def `_feedback_chapter` L98
- def `_feedback_tags` L108
- def `parse_feedback_record` L118
- def `parse_feedback_line` L147
- def `load_feedback_jsonl` L159
- def `_collect_tag_stats` L172
- def `_build_signals` L185
- def `_collect_error_items` L206
- def `summarize_feedback_trends` L219
- def `_pacing_suggestions` L256
- def `_feedback_trend_suggestions` L283
- def `_error_fix_suggestions` L305
- def `build_outline_adjustment_suggestions` L321
- def `apply_suggestions_to_outline` L340
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- outline_enhancement_engine
- reader_expectation_engine

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_reader_feedback_validation.py
- tests/test_reader_feedback_loop.py
