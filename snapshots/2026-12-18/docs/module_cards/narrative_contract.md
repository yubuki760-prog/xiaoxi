# 模块卡 · core/narrative_contract

> 源: `core/narrative_contract.py` · 715 行 · 卡生成于 mtime 1797002335
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- def `_g` L82
- def `_clean_lines` L90
- def `_render_extra_grants` L111
- def `_num` L119
- def `_arc_opening_lines` L133
- def `_kv_line` L145
- def `_turning_line` L155
- def `_thread_item_text` L166
- def `_thread_lines` L175
- def `_valley_line` L190
- def `_arc_direction_block` L200
- def `_arc_warnings_block` L222
- def `_arc_beat_block` L230
- def `_arc_span_line` L255
- def `_arc_close_hint_lines` L272
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_prompt_context_mixin
- outline_constraint_mixin
- plot_arc_generator
- reasoning_engine
- setting_card_manager

## 它依赖的 core 模块
- authoring_meta_quarantine
- projection_context_status

## 读取的配置键
- （无）

## 相关测试
- tests/test_authoring_meta_quarantine.py
- tests/test_chapter_prompt_weight_reduction.py
- tests/test_legacy_narrative_contract_shapes.py
- tests/test_projection_prompt_staleness.py
