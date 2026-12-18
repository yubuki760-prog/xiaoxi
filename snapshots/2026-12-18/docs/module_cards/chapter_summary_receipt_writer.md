# 模块卡 · core/chapter_summary_receipt_writer

> 源: `core/chapter_summary_receipt_writer.py` · 58 行 · 卡生成于 mtime 1797163316
> 职责: 六件套写入后的摘要投影回执；只更新与 accepted hash 匹配的 summary。

## 入口符号（行号定位用，禁止整读源码）
- def `summary_receipt_state` L10
- def `mark_summary_rebuilt` L27

## 调用方（谁 import 它）
- chapter_persistence_service

## 它依赖的 core 模块
- chapter_artifact_recovery
- chapter_lifecycle
- chapter_state_store
- chapter_summary_evidence
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
