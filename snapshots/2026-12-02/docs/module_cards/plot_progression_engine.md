# 模块卡 · core/plot_progression_engine

> 源: `core/plot_progression_engine.py` · 1721 行 · 卡生成于 mtime 1796044460
> 职责: 剧情进展引擎 - 筱溪写作系统 1.39.01

## 入口符号（行号定位用，禁止整读源码）
- class `TurningPointType` L94
- class `TurningPointStatus` L108
- class `SuspenseStatus` L118
- class `ThemeStage` L127
- class `ValleyType` L136
- class `TurningPoint` L150
- class `SuspenseThread` L206
- class `ThemeSeed` L256
- class `ValleySlot` L298
- class `ChapterNarrativeGoal` L342
- class `PlotProgressionEngine` L374
- def `get_plot_progression_engine` L1644
- def `global_plot_engine` L1667
- def `plan_turning_point` L1673
- def `register_suspense` L1690
- def `plant_theme` L1705
- def `get_chapter_directive` L1718
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- chapter_generator
- plot_arc_generator

## 它依赖的 core 模块
- chapter_writing_planner
- event_bus
- plot_phase_judge_engine
- safe_exceptions
- writing_constants

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_b2c_migration_sites.py
- test_50w/test_new_modules.py
- core/tests/test_p2_middle_stage.py
