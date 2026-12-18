# 模块卡 · core/arc_six_piece_persistence

> 源: `core/arc_six_piece_persistence.py` · 81 行 · 卡生成于 mtime 1797265349
> 职责: 弧流章节的六件套事务落盘；失败只标记投影待补偿，不回滚 accepted。

## 入口符号（行号定位用，禁止整读源码）
- def `_subscriber` L12
- def `_accepted_identity` L26
- def `_event_payload` L35
- def `persist_arc_six_piece` L55

## 调用方（谁 import 它）
- ai_controller_helpers

## 它依赖的 core 模块
- chapter_accepted_summary
- chapter_persistence_subscriber
- project_layout
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_arc_accepted_identity_projection.py
