# 模块卡 · core/chapter_prompt_summary

> 源: `core/chapter_prompt_summary.py` · 132 行 · 卡生成于 mtime 1797494787
> 职责: 章节 prompt 的前情摘要过滤与格式化；不把未来章/自身摘要喂回新章。

## 入口符号（行号定位用，禁止整读源码）
- def `_row_chapter` L12
- def `_split_rows` L28
- def `_needs_rebuild` L51
- def `_stale_warning` L57
- def `_summary_line` L64
- def `previous_summary_lines` L83
- def `card_summary_lines` L89
- def `format_context_summary` L106

## 调用方（谁 import 它）
- chapter_prompt_assembly_mixin

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_prompt_summary_chapter_boundary.py
- tests/test_progress_summary_provenance.py
