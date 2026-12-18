# 模块卡 · core/chapter_text_risk_signals

> 源: `core/chapter_text_risk_signals.py` · 218 行 · 卡生成于 mtime 1797407551
> 职责: 章节文本风险信号：高置信近似段落重复与章末推进复核。

## 入口符号（行号定位用，禁止整读源码）
- def `_normalize` L49
- def `_grams` L53
- def `_similarity` L57
- def `_source_error` L65
- def `_repetition_findings` L78
- def `_coverage_status` L121
- def `_resolve_previous_chapters` L133
- def `analyze_text_risks` L145
- def `apply_text_risk_signals` L196

## 调用方（谁 import 它）
- arc_beat_repetition_guard
- book_ending_audit
- quality_mechanical_acceptance

## 它依赖的 core 模块
- chapter_ending_progress
- chapter_repeated_clauses
- chapter_text_audit
- chapter_within_repetition

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_ending_progress_signals.py
- tests/test_chapter_text_risk_signals.py
- tests/test_within_chapter_repetition.py
