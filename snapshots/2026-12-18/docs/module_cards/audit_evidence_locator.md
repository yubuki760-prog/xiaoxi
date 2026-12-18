# 模块卡 · core/audit_evidence_locator

> 源: `core/audit_evidence_locator.py` · 185 行 · 卡生成于 mtime 1797142111
> 职责: 终审 finding 的正文 hash、引文定位与 unlocatable_evidence 标记。

## 入口符号（行号定位用，禁止整读源码）
- def `normalize_quote` L14
- def `content_hash` L18
- def `normalized_with_offsets` L22
- def `default_source_file` L33
- def `_quote_value` L42
- def `_chapter_index` L55
- def `_source_metadata` L70
- def `_unlocatable_item` L80
- def `_ellipsis_segments` L99
- def `_locate_segments` L106
- def `_locate_quote` L121
- def `quote_has_text_evidence` L137
- def `attach_locatable_evidence` L146

## 调用方（谁 import 它）
- audit_finding_evidence
- book_audit_chapter_loader
- book_final_audit

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_audit_evidence_locator.py
- tests/test_ending_progress_audit.py
