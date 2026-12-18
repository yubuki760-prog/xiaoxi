# 模块卡 · core/prose_local_revision

> 源: `core/prose_local_revision.py` · 31 行 · 卡生成于 mtime 1796982716
> 职责: 局部修订公开兼容入口；实现位于 prose_revision_core / prose_revision_service。

## 入口符号（行号定位用，禁止整读源码）
- def `__getattr__` L26

## 调用方（谁 import 它）
- prose_reading_app
- prose_revision_commands

## 它依赖的 core 模块
- prose_revision_core
- prose_revision_service

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_receipt_import_contract.py
- tests/test_prose_local_revision.py
- tests/test_prose_reading_panel.py
- tests/test_revision_projection_export_e2e.py
