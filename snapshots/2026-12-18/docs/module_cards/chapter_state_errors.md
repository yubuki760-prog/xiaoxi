# 模块卡 · core/chapter_state_errors

> 源: `core/chapter_state_errors.py` · 21 行 · 卡生成于 mtime 1797531960
> 职责: 章节状态仓储的稳定异常身份；供状态机、回执和调用方共享。

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterStoreError` L4
- class `ExternalModificationError` L8

## 调用方（谁 import 它）
- chapter_projection_receipt
- chapter_quality_receipt
- chapter_state_recovery_service
- chapter_state_store
- projection_receipts

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_receipt_import_contract.py
