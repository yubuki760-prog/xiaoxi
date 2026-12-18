# 模块卡 · core/quality_foreshadow_view

> 源: `core/quality_foreshadow_view.py` · 106 行 · 卡生成于 mtime 1797506743
> 职责: 质量上下文的伏笔只读视图：旧 accepted 证据不得冒充当前伏笔。

## 入口符号（行号定位用，禁止整读源码）
- def `is_auto_seed_row` L14
- def `accepted_hashes_from_chapters` L24
- def `disk_foreshadows` L32
- def `chapter_allowed` L43
- def `filter_stale_chapters` L63
- def `_planted_chapter` L80
- def `_projection_status` L85
- def `load_foreshadows` L94

## 调用方（谁 import 它）
- book_final_audit_foreshadow
- quality_context_assembler

## 它依赖的 core 模块
- chapter_state_store

## 读取的配置键
- （无）

## 相关测试
- tests/test_foreshadow_auto_seed_hash_binding.py
