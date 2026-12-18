# 模块卡 · core/verified_previous_context

> 源: `core/verified_previous_context.py` · 164 行 · 卡生成于 mtime 1797517478
> 职责: 新章只把显式实际摘要当前情事实；其他摘要来源降级为 accepted 末尾短线索。

## 入口符号（行号定位用，禁止整读源码）
- def `_trusted_progress_summary` L20
- def `mark_untrusted_text` L40
- def `_mark_untrusted_row` L48
- def `_sanitize_progress_summary_row` L63
- def `_before_current_chapter` L79
- def `_progress_summary_rows` L89
- def `_latest_key_events` L100
- def `sanitize_progress_context` L107
- def `_mark_untrusted_block` L127
- def `_archive_block_untrusted` L134
- def `sanitize_archived_summaries` L147

## 调用方（谁 import 它）
- chapter_generator_context_helpers
- chapter_prompt_assembly_mixin
- context_builder
- outline_reconciliation_service
- plot_arc_generator
- plot_flow_session
- writing_context_contract

## 它依赖的 core 模块
- accepted_chapter_record_reader
- projection_archive_status
- verified_previous_block_builder

## 读取的配置键
- （无）

## 相关测试
- tests/test_flow_previous_accepted_context.py
- tests/test_verified_previous_context.py
- tests/test_verified_previous_context_stale_marks.py
- tests/test_verified_previous_scene_paragraphs.py
