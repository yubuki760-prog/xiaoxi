# 模块卡 · core/chapter_lifecycle

> 源: `core/chapter_lifecycle.py` · 347 行 · 卡生成于 mtime 1796623986
> 职责: 章节双轴生命周期：质量处置轴与来源/用户确认轴分离。

## 入口符号（行号定位用，禁止整读源码）
- class `IllegalStateTransitionError` L53
- class `ChapterState` L72
- class `RevisionMismatchError` L331
- def `content_sha256` L61
- def `_now` L67
- def `legacy_chapter_state` L335

## 调用方（谁 import 它）
- audit_freshness
- book_export_service
- book_run_adapter
- chapter_artifact_recovery
- chapter_generation_commit
- chapter_persistence_subscriber
- chapter_state_store
- context_state_bridge
- projection_receipts
- prose_local_revision
- …共 11 个

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac12_export_matrix.py
- tests/test_book_export_service.py
- tests/test_book_final_audit.py
- tests/test_book_run.py
- tests/test_chapter_lifecycle.py
