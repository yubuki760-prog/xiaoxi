# 模块卡 · core/memory_timeline_integrity

> 源: `core/memory_timeline_integrity.py` · 75 行 · 卡生成于 mtime 1797415473
> 职责: 时间线投影的非法旧记录隔离与重复事件 ID 保护。

## 入口符号（行号定位用，禁止整读源码）
- def `chapter_sort_key` L12
- def `quarantine_invalid_chapters` L20
- def `_new_invalid_records` L40
- def `_same_event` L49
- def `unique_event_ids` L53

## 调用方（谁 import 它）
- memory_projection_rebuild

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
