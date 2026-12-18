# 模块卡 · core/unified_quality_pipeline

> 源: `core/unified_quality_pipeline.py` · 1820 行 · 卡生成于 mtime 1796365274
> 职责: 统一质量流水线（Unified Quality Pipeline, UQP）

## 入口符号（行号定位用，禁止整读源码）
- class `QualityPipelineState` L53
- class `QualityStage` L63
- class `QualityDimensionCategory` L72
- class `IssueSeverity` L83
- class `UnifiedQualityDimension` L93
- class `QualityIssue` L114
- class `QualityEvaluationResult` L133
- class `QualityReport` L158
- class `QualityVersionRecord` L238
- class `QualityChangeEvent` L252
- class `UnifiedDimensionRegistry` L277
- class `QualityEvaluationStrategy` L591
- class `BasicQualityStrategy` L669
- class `ToxicPointStrategy` L765
- class `PredictiveQualityStrategy` L839
- def `get_dimension_registry` L576
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_component_init_mixin

## 它依赖的 core 模块
- log_compat
- narrative_structure_engine
- safe_utils
- sensitive_word_gate
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_b2c_migration_sites.py
- tests/test_compliance_gate.py
- tests/test_scene_structure.py
- test_50w/test_new_modules.py
