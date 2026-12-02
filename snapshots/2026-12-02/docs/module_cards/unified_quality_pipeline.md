# 模块卡 · core/unified_quality_pipeline

> 源: `core/unified_quality_pipeline.py` · 1706 行 · 卡生成于 mtime 1792394513
> 职责: 统一质量流水线（Unified Quality Pipeline, UQP）

## 入口符号（行号定位用，禁止整读源码）
- class `QualityPipelineState` L52
- class `QualityStage` L62
- class `QualityDimensionCategory` L71
- class `IssueSeverity` L82
- class `UnifiedQualityDimension` L92
- class `QualityIssue` L113
- class `QualityEvaluationResult` L132
- class `QualityReport` L157
- class `QualityVersionRecord` L237
- class `QualityChangeEvent` L251
- class `UnifiedDimensionRegistry` L276
- class `QualityEvaluationStrategy` L590
- class `BasicQualityStrategy` L668
- class `ToxicPointStrategy` L764
- class `PredictiveQualityStrategy` L838
- def `get_dimension_registry` L575
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- log_compat
- safe_utils
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_b2c_migration_sites.py
- test_50w/test_new_modules.py
