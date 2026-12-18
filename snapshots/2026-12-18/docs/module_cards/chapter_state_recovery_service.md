# 模块卡 · core/chapter_state_recovery_service

> 源: `core/chapter_state_recovery_service.py` · 42 行 · 卡生成于 mtime 1797531960
> 职责: 章节恢复用例：隔离、中断恢复、投影修复与冲突返回。

## 入口符号（行号定位用，禁止整读源码）
- def `_current_or_repair` L7
- def `recover_chapter` L28

## 调用方（谁 import 它）
- chapter_state_store

## 它依赖的 core 模块
- chapter_projection_current_recovery
- chapter_state_errors

## 读取的配置键
- （无）

## 相关测试
- tests/test_import_cycles.py
