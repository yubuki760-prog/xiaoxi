# 模块卡 · core/arc_outline_context

> 源: `core/arc_outline_context.py` · 199 行 · 卡生成于 mtime 1797422361
> 职责: 弧生成的请求区间裁剪与章纲渲染；保留全局章号，不把卷内编号当全书编号。

## 入口符号（行号定位用，禁止整读源码）
- def `_number` L9
- def `_arc_span` L18
- def `_in_range` L23
- def `_clip_sources` L27
- def `_beat_number` L36
- def `_clip_beats` L44
- def `clip_arc_to_request` L56
- def `requested_word_target` L75
- def `_render_chapter` L84
- def `render_arc_chapter_outline` L98
- def `_find_chapter_row` L110
- def `_outline_rows` L117
- def `_next_chapter_row` L128
- def `_next_chapter_details` L136
- def `_free_action_precondition` L153
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_helpers
- chapter_rewrite_guide_feedback
- outline_reconciliation_service
- plot_arc_generator

## 它依赖的 core 模块
- opening_reader_contract
- story_structure_context

## 读取的配置键
- （无）

## 相关测试
- tests/test_arc_next_chapter_boundary.py
- tests/test_identity_pronoun_prompt_contract.py
- tests/test_outline_previous_reconciliation.py
