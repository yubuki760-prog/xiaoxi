# 模块卡 · core/quality_quote_evidence

> 源: `core/quality_quote_evidence.py` · 103 行 · 卡生成于 mtime 1797404373
> 职责: 质量引文归一化与 exact/partial/missing 定位口径。

## 入口符号（行号定位用，禁止整读源码）
- def `normalized_evidence_text` L9
- def `_quote_parts` L20
- def `_unmatched_parts_status` L28
- def `_near_complete_match` L40
- def `quote_match_status` L56
- def `quote_found_in_chapter` L75
- def `quote_exact_in_chapter` L79
- def `quote_or_ordered_segments_in_chapter` L83

## 调用方（谁 import 它）
- adjacent_chapter_review
- fact_pipeline
- memory_fact_normalization
- outline_previous_reconciliation
- quality_evidence_guard
- quality_genre_evidence
- quality_quote_context

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
