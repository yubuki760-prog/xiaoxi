# 模块卡 · core/narrative_structure_engine

> 源: `core/narrative_structure_engine.py` · 3017 行 · 卡生成于 mtime 1796622222
> 职责: 叙事结构引擎（V7.15-1）。

## 入口符号（行号定位用，禁止整读源码）
- class `ActBeat` L351
- class `StoryPhaseRecord` L384
- class `BeatCompleteness` L426
- class `ArcProgress` L459
- class `StructureIssue` L502
- class `PhaseConstraint` L535
- class `PhaseSuggestion` L573
- class `NarrativeStructureEngine` L881
- class `SceneUnit` L2812
- class `SceneStructureReport` L2829
- class `SceneStructureAnalyzer` L2859
- def `get_narrative_structure_engine` L2758
- def `reset_narrative_structure_engine` L2768
- def `_split_scenes` L2845
- def `get_scene_structure_analyzer` L2951
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_writing_planner
- quality_dimension_scoring_mixin
- unified_quality_pipeline

## 它依赖的 core 模块
- event_bus
- paths
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_beat_remaining_count_contract.py
- tests/test_event_bus_unification.py
- tests/test_ghost_phase_and_quality_delegate.py
- tests/test_scene_structure.py
