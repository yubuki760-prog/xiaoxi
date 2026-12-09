# 模块卡 · core/plot_arc_generator

> 源: `core/plot_arc_generator.py` · 1530 行 · 卡生成于 mtime 1796368440
> 职责: 剧情弧连续生成器（Plot Arc Continuous Generator）

## 入口符号（行号定位用，禁止整读源码）
- class `PlotArcResult` L46
- class `PlotArcGenerator` L59
- def `_fallback_log` L36
- def `_fom_extend_vol_chapters` L1281
- def `_fom_collect_chapters` L1286
- def `_fom_trace_empty_outline` L1302
- def `_fom_ch_num` L1315
- def `_fom_renumber_chapters` L1323
- def `_fom_event_text` L1333
- def `_fom_explicit_events` L1345
- def `_fom_split_summary_events` L1349
- def `_fom_chapter_events` L1354
- def `_fom_cjk_bigrams` L1364
- def `_fom_build_topics` L1379
- def `_fom_condense_summary` L1398
- def `_fom_flush_arc` L1415
- def `_fom_should_split` L1422
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_component_init_mixin

## 它依赖的 core 模块
- config
- fallback_trace
- first_paragraph_hook_engine
- foreshadowing_payoff_manager
- lore_revelation_manager
- narrative_contract
- opening_chapter_engine
- plot_progression_engine
- smart_chapter_splitter

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_arc_routing.py
- tests/test_arc_range_guard.py
- tests/test_call_model_options_bridge.py
- tests/test_d_range_clamp_planning.py
- tests/test_opening_fallback_marking.py
