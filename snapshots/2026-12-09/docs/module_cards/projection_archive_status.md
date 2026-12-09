# 模块卡 · core/projection_archive_status

> 源: `core/projection_archive_status.py` · 104 行 · 卡生成于 mtime 1796671532
> 职责: 归档摘要/种子的投影状态检查；从 projection_context_status 拆出。

## 入口符号（行号定位用，禁止整读源码）
- def `_projection_item` L10
- def `_archive_chapter_numbers` L15
- def `_archive_state_has_stale_chapter` L33
- def `archived_range_has_stale_projection` L47
- def `_summary_is_strict_previous` L61
- def `_summary_marked_stale` L70
- def `_previous_has_stale` L74
- def `midterm_source_has_stale_projection` L82
- def `seeds_with_projection_warnings` L94

## 调用方（谁 import 它）
- projection_context_status

## 它依赖的 core 模块
- chapter_state_store
- projection_context_status

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
