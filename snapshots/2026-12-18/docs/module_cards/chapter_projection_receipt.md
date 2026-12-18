# 模块卡 · core/chapter_projection_receipt

> 源: `core/chapter_projection_receipt.py` · 98 行 · 卡生成于 mtime 1797181214
> 职责: 审计/导出成功后的派生投影回执；不把其他未重建项顺带标绿。

## 入口符号（行号定位用，禁止整读源码）
- class `DerivedProjectionReceiptMixin` L18
- def `_now_iso` L14

## 调用方（谁 import 它）
- chapter_state_store
- projection_receipts

## 它依赖的 core 模块
- chapter_lifecycle
- chapter_state_errors
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_receipt_import_contract.py
