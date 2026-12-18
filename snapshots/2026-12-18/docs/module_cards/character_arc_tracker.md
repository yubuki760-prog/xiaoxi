# 模块卡 · core/character_arc_tracker

> 源: `core/character_arc_tracker.py` · 178 行 · 卡生成于 mtime 1796919042
> 职责: 人物弧光跨章追踪（质量增强批D）。

## 入口符号（行号定位用，禁止整读源码）
- def `_merge_chapter_spans` L25
- def `_rec` L40
- def `_entry_chapter` L44
- def `_ingest_trajectory_entry` L53
- def `_ingest_trajectory` L72
- def `_timeline_range` L80
- def `_ingest_timeline_entry` L89
- def `_ingest_timeline` L111
- def `_finalize` L119
- def `build_arc_progress` L142
- def `build_arc_hints` L155

## 调用方（谁 import 它）
- ai_controller_helpers
- book_narrative_candidates

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_character_arc_tracker.py
- tests/test_legacy_character_arc_tracker.py
