# 模块卡 · core/chapter_writing_planner

> 源: `core/chapter_writing_planner.py` · 1831 行 · 卡生成于 mtime 1796044448
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ConstraintType` L114
- class `WritingObjective` L129
- class `WritingConstraint` L147
- class `ChapterStrategy` L165
- class `WritingPlan` L183
- class `ChapterWritingPlanner` L268
- def `_get_keyed_singleton` L248
- def `get_chapter_writing_planner` L1817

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
- core/tests/test_p2_middle_stage.py
