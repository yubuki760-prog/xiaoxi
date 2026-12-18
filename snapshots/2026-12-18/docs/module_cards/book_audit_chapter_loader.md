# 模块卡 · core/book_audit_chapter_loader

> 源: `core/book_audit_chapter_loader.py` · 108 行 · 卡生成于 mtime 1797180389
> 职责: 终审章节补读：accepted 之外可审计 S1/失败候选，但不改变 formal 资格。

## 入口符号（行号定位用，禁止整读源码）
- def `_read` L10
- def `_candidate_path` L14
- def `_audit_body` L20
- def `_existing_content_row` L46
- def `enrich_audit_chapter_content` L59
- def `load_audit_chapters` L84

## 调用方（谁 import 它）
- audit_freshness
- book_final_audit

## 它依赖的 core 模块
- audit_evidence_locator
- book_export_service
- chapter_lifecycle
- chapter_state_store

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_audit_chapter_loader.py
