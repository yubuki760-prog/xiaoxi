# 模块卡 · core/plot_arc_generator

> 源: `core/plot_arc_generator.py` · 1453 行 · 卡生成于 mtime 1797435427
> 职责: 剧情弧连续生成器（Plot Arc Continuous Generator）

## 入口符号（行号定位用，禁止整读源码）
- class `PlotArcResult` L102
- class `PlotArcGenerator` L115
- def `_fallback_log` L92
- def `get_plot_arc_generator` L1451

## 调用方（谁 import 它）
- ai_controller_component_init_mixin

## 它依赖的 core 模块
- arc_beat_normalization
- arc_beat_repetition_guard
- arc_outline_context
- beat_result_evidence
- chapter_revision_action_policy
- config
- fallback_trace
- foreshadowing_payoff_manager
- lore_revelation_manager
- narrative_contract

## 读取的配置键
- （无）

## 相关测试
- tests/test_accepted_chapter_replay_guard.py
- tests/test_ai_controller_arc_routing.py
- tests/test_arc_accepted_side_effects.py
- tests/test_arc_beat_budget.py
- tests/test_arc_beat_self_repetition_guard.py
