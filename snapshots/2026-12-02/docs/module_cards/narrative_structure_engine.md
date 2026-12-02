# 模块卡 · core/narrative_structure_engine

> 源: `core/narrative_structure_engine.py` · 2827 行 · 卡生成于 mtime 1791628410
> 职责: 叙事结构引擎（V7.15-1）。

## 入口符号（行号定位用，禁止整读源码）
- class `ActBeat` L350
- class `StoryPhaseRecord` L383
- class `BeatCompleteness` L425
- class `ArcProgress` L458
- class `StructureIssue` L501
- class `PhaseConstraint` L534
- class `PhaseSuggestion` L572
- class `NarrativeStructureEngine` L880
- def `get_narrative_structure_engine` L2758
- def `reset_narrative_structure_engine` L2768

## 调用方（谁 import 它）
- chapter_writing_planner
- quality_inspector

## 它依赖的 core 模块
- event_bus
- paths
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_event_bus_unification.py
