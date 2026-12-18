# 模块卡 · core/projection_receipts

> 源: `core/projection_receipts.py` · 110 行 · 卡生成于 mtime 1796974244
> 职责: 审计/导出投影的批量回执入口；状态更新实现见 chapter_projection_receipt。

## 入口符号（行号定位用，禁止整读源码）
- def `mark_audit_projections_current` L17
- def `_export_eligible` L48
- def `_one_export_receipt` L59
- def `_sync_manifest_record` L83
- def `mark_export_projections_current` L96

## 调用方（谁 import 它）
- book_export_service
- book_final_audit

## 它依赖的 core 模块
- chapter_lifecycle
- chapter_projection_receipt
- chapter_state_errors
- chapter_state_store

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_export_service.py
- tests/test_chapter_receipt_import_contract.py
- tests/test_revision_projection_export_e2e.py
