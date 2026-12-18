# 模块卡 · core/projection_archive_status

> 源: `core/projection_archive_status.py` · 129 行 · 卡生成于 mtime 1797331956
> 职责: 归档摘要/种子的投影状态检查；从 projection_context_status 拆出。

## 入口符号（行号定位用，禁止整读源码）
- class `ArchiveRangeUnverifiableError` L12
- def `_projection_item` L16
- def `_formal_chapter_numbers` L21
- def `_chapter_range_numbers` L35
- def `_archive_chapter_numbers` L45
- def `_archive_state_has_stale_chapter` L50
- def `archived_range_has_stale_projection` L64
- def `_summary_is_strict_previous` L81
- def `_summary_marked_stale` L90
- def `_previous_has_stale` L94
- def `midterm_source_has_stale_projection` L102
- def `stale_foreshadow_note` L114
- def `seeds_with_projection_warnings` L121

## 调用方（谁 import 它）
- projection_context_status
- verified_previous_context

## 它依赖的 core 模块
- chapter_state_store

## 读取的配置键
- （无）

## 相关测试
- tests/test_extended_import_cycles.py
- tests/test_projection_archive_range.py
