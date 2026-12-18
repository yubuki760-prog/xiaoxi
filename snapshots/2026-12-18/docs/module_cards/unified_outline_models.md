# 模块卡 · core/unified_outline_models

> 源: `core/unified_outline_models.py` · 411 行 · 卡生成于 mtime 1796751533
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `OutlinePipelineContext` L10
- class `OutlineState` L17
- class `PipelineStage` L52
- class `OutlineChangeType` L80
- class `SelfHealLevel` L100
- class `DriftSeverity` L128
- class `OutlineChapter` L173
- class `OutlineVolume` L210
- class `OutlineVersionRecord` L234
- class `OutlineChangeEvent` L261
- class `DriftReport` L278
- class `GenerationStrategy` L292
- class `EnhancementStrategy` L333
- class `QualityEvaluationStrategy` L358
- class `OutlinePipelinePlugin` L385
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- unified_outline_chapter_mixin
- unified_outline_compat_mixin
- unified_outline_crud_mixin
- unified_outline_generation_mixin
- unified_outline_governance_mixin
- unified_outline_pipeline
- unified_outline_state_machine
- unified_outline_support

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_extended_import_cycles.py
