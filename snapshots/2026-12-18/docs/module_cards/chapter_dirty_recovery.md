# 模块卡 · core/chapter_dirty_recovery

> 源: `core/chapter_dirty_recovery.py` · 72 行 · 卡生成于 mtime 1797050545
> 职责: 章节 state_dirty 补偿重放：只处理带事件/文件快照的可重建操作。

## 入口符号（行号定位用，禁止整读源码）
- def `_is_chapter_artifact` L9
- def `_safe_chapter_file` L17
- def `replay_dirty_compensations` L34

## 调用方（谁 import 它）
- chapter_persistence_subscriber

## 它依赖的 core 模块
- chapter_persistence_service
- project_persistence_manager

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_projection_exception_recovery.py
- tests/test_chapter_receipt_import_contract.py
- tests/test_legacy_dirty_recovery_paths.py
