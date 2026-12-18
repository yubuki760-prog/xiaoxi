# 模块卡 · core/chapter_text_audit

> 源: `core/chapter_text_audit.py` · 230 行 · 卡生成于 mtime 1797178398
> 职责: 章节文本确定性审计：完全重复、严重篇幅异常与可解释证据。

## 入口符号（行号定位用，禁止整读源码）
- def `non_whitespace_count` L24
- def `_paragraphs` L28
- def `_digest` L42
- def `_finding` L47
- def `_previous_paragraphs` L57
- def `_within_chapter_findings` L70
- def `_cross_chapter_findings` L86
- def `_paragraph_hard_findings` L101
- def `audit_chapter_text` L117
- def `load_previous_paragraphs` L150
- def `_reconcile_legacy_word_count` L165
- def `extend_quality_text_findings` L194
- def `attach_text_audit` L213

## 调用方（谁 import 它）
- arc_beat_repetition_guard
- chapter_generation_quality_mixin
- chapter_text_risk_signals
- quality_mechanical_acceptance

## 它依赖的 core 模块
- chapter_length_audit
- chapter_prose_view

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_length_wiring.py
- tests/test_chapter_text_audit.py
- tests/test_chapter_text_risk_signals.py
- tests/test_within_chapter_repetition.py
