# 模块卡 · core/conflict_arc_tracker

> 源: `core/conflict_arc_tracker.py` · 406 行 · 卡生成于 mtime 1797358713
> 职责: 冲突弧线追踪器（Conflict Arc Tracker, CAT）

## 入口符号（行号定位用，禁止整读源码）
- class `ConflictRecord` L75
- class `ConflictMix` L122
- class `ArcTrackerLifecycle` L131
- class `ConflictArcTracker` L152
- def `get_conflict_arc_tracker` L377
- def `reset_conflict_arc_tracker` L401

## 调用方（谁 import 它）
- chapter_writing_planner
- emotional_arc_engine
- quality_dimension_scoring_mixin

## 它依赖的 core 模块
- enhanced_event_bus
- paths
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_conflict_arc_input_resilience.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_quality_report_views.py
