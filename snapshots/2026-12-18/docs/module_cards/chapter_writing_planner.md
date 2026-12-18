# 模块卡 · core/chapter_writing_planner

> 源: `core/chapter_writing_planner.py` · 1968 行 · 卡生成于 mtime 1797395583
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ConstraintType` L114
- class `WritingObjective` L162
- class `WritingConstraint` L180
- class `ChapterStrategy` L198
- class `WritingPlan` L218
- class `ChapterWritingPlanner` L303
- def `_get_keyed_singleton` L283
- def `get_chapter_writing_planner` L1954

## 调用方（谁 import 它）
- plot_progression_engine

## 它依赖的 core 模块
- character_voice_fingerprint
- config
- conflict_arc_tracker
- dynamic_narrative_profile
- emotional_arc_engine
- event_emit_mixin
- foreshadowing_payoff_manager
- json_utils
- log_compat
- narrative_pacing_analyzer

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_b2c_migration_sites.py
- tests/test_character_voice_schema_compat.py
- tests/test_emotional_arc_project_scoping.py
- tests/test_ghost_phase_and_quality_delegate.py
- core/tests/test_p2_middle_stage.py
