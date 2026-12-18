# 模块卡 · core/narrative_structure_engine

> 源: `core/narrative_structure_engine.py` · 2937 行 · 卡生成于 mtime 1797532243
> 职责: 叙事结构引擎（V7.15-1）。

## 入口符号（行号定位用，禁止整读源码）
- class `ActBeat` L289
- class `StoryPhaseRecord` L322
- class `BeatCompleteness` L364
- class `ArcProgress` L397
- class `StructureIssue` L440
- class `PhaseConstraint` L473
- class `PhaseSuggestion` L511
- class `NarrativeStructureEngine` L819
- class `SceneUnit` L2732
- class `SceneStructureReport` L2749
- class `SceneStructureAnalyzer` L2779
- def `get_narrative_structure_engine` L2678
- def `reset_narrative_structure_engine` L2688
- def `_split_scenes` L2765
- def `get_scene_structure_analyzer` L2871
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_writing_planner
- quality_dimension_scoring_mixin
- quality_scene_structure_check
- unified_quality_pipeline

## 它依赖的 core 模块
- event_bus
- narrative_phase_constants
- narrative_phase_linkage
- paths
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_beat_remaining_count_contract.py
- tests/test_event_bus_unification.py
- tests/test_ghost_phase_and_quality_delegate.py
- tests/test_import_cycles.py
- tests/test_inspection_coverage.py
