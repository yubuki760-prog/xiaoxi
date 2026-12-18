# 模块卡 · core/chapter_prose_view

> 源: `core/chapter_prose_view.py` · 62 行 · 卡生成于 mtime 1797098149
> 职责: 质检使用的正文视图：排除导演备注/章节标题，不修改候选原文。

## 入口符号（行号定位用，禁止整读源码）
- def `prose_without_production_notes` L10
- def `normalize_chinese_dialogue_quotes` L19
- def `normalize_generation_prose` L26
- def `normalize_inspection_generation` L41
- def `prose_paragraphs` L52

## 调用方（谁 import 它）
- arc_chapter_rewrite
- book_run_word_reconciliation
- chapter_generation_pipeline_mixin
- chapter_quality_decision
- chapter_quality_gateway
- chapter_text_audit
- opening_scorer
- quality_opening_check_mixin

## 它依赖的 core 模块
- chapter_lifecycle

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_text_audit.py
- tests/test_generation_production_note_cleaning.py
- tests/test_opening_identity_fact_checks.py
