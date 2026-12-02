# 模块卡 · core/plot_arc_generator

> 源: `core/plot_arc_generator.py` · 1466 行 · 卡生成于 mtime 1792085372
> 职责: 剧情弧连续生成器（Plot Arc Continuous Generator）

## 入口符号（行号定位用，禁止整读源码）
- class `PlotArcResult` L37
- class `PlotArcGenerator` L50
- def `_fom_extend_vol_chapters` L1217
- def `_fom_collect_chapters` L1222
- def `_fom_trace_empty_outline` L1238
- def `_fom_ch_num` L1251
- def `_fom_renumber_chapters` L1259
- def `_fom_event_text` L1269
- def `_fom_explicit_events` L1281
- def `_fom_split_summary_events` L1285
- def `_fom_chapter_events` L1290
- def `_fom_cjk_bigrams` L1300
- def `_fom_build_topics` L1315
- def `_fom_condense_summary` L1334
- def `_fom_flush_arc` L1351
- def `_fom_should_split` L1358
- def `_fom_cluster_arcs` L1384
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller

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
- tests/test_opening_fallback_marking.py
- tests/test_plot_arc_flexibility.py
- test_50w/test_new_modules.py
