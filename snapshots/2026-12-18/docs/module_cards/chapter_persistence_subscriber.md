# 模块卡 · core/chapter_persistence_subscriber

> 源: `core/chapter_persistence_subscriber.py` · 162 行 · 卡生成于 mtime 1797426702
> 职责: 章节落盘订阅与项目注册的兼容入口；实现已迁至 chapter_persistence_service。

## 入口符号（行号定位用，禁止整读源码）
- def `_project_key` L107
- def `replay_dirty_compensations` L114
- def `register` L123
- def `deactivate_project` L152

## 调用方（谁 import 它）
- ai_controller_writing_entry_mixin
- arc_six_piece_persistence
- book_run_adapter
- chapter_application_service

## 它依赖的 core 模块
- chapter_dirty_recovery
- chapter_persistence_service
- project_layout
- project_persistence_manager
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_event_replay.py
- tests/test_ac4_projection_compensation.py
- tests/test_ac4_projection_exception_recovery.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac4_r3_review_regressions.py
