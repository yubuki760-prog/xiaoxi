# 模块卡 · core/chapter_lifecycle

> 源: `core/chapter_lifecycle.py` · 354 行 · 卡生成于 mtime 1796918013
> 职责: 章节双轴生命周期：质量处置轴与来源/用户确认轴分离。

## 入口符号（行号定位用，禁止整读源码）
- class `IllegalStateTransitionError` L54
- class `ChapterState` L73
- class `RevisionMismatchError` L338
- def `content_sha256` L62
- def `_now` L68
- def `legacy_chapter_state` L342

## 调用方（谁 import 它）
- audit_freshness
- book_audit_chapter_loader
- book_export_service
- book_run_adapter
- chapter_accepted_quality_recovery
- chapter_artifact_recovery
- chapter_generation_commit
- chapter_projection_receipt
- chapter_prose_view
- chapter_state_store
- …共 17 个

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac12_export_matrix.py
- tests/test_book_audit_freshness.py
- tests/test_book_export_format_identity.py
- tests/test_book_export_service.py
- tests/test_chapter_lifecycle.py
