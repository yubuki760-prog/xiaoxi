# 模块卡 · core/projection_receipts

> 源: `core/projection_receipts.py` · 182 行 · 卡生成于 mtime 1796651861
> 职责: 审计/导出成功后的派生投影回执；不把其他未重建项顺带标绿。

## 入口符号（行号定位用，禁止整读源码）
- class `DerivedProjectionReceiptMixin` L19
- def `_now_iso` L13
- def `mark_audit_projections_current` L89
- def `_export_eligible` L120
- def `_one_export_receipt` L131
- def `_sync_manifest_record` L155
- def `mark_export_projections_current` L168

## 调用方（谁 import 它）
- book_export_service
- book_final_audit
- chapter_state_store

## 它依赖的 core 模块
- chapter_lifecycle
- chapter_state_store
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_export_service.py
- tests/test_revision_projection_export_e2e.py
