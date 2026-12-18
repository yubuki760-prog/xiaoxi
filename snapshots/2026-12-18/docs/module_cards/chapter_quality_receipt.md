# 模块卡 · core/chapter_quality_receipt

> 源: `core/chapter_quality_receipt.py` · 94 行 · 卡生成于 mtime 1797318991
> 职责: 当前 accepted hash 的质量复评回执；隔离章节状态仓储的质量写入职责。

## 入口符号（行号定位用，禁止整读源码）
- class `QualityHashConflictError` L16
- class `QualityReevaluationMixin` L20
- def `local_now` L12

## 调用方（谁 import 它）
- chapter_state_store

## 它依赖的 core 模块
- chapter_state_errors
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_accepted_quality_reopen.py
- tests/test_chapter_receipt_import_contract.py
