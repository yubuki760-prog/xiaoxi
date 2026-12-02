# 模块卡 · core/unified_outline_pipeline

> 源: `core/unified_outline_pipeline.py` · 3343 行 · 卡生成于 mtime 1796045178
> 职责: 统一大纲流水线（UnifiedOutlinePipeline）

## 入口符号（行号定位用，禁止整读源码）
- class `OutlineState` L51
- class `PipelineStage` L86
- class `OutlineChangeType` L114
- class `SelfHealLevel` L134
- class `DriftSeverity` L162
- class `OutlineChapter` L212
- class `OutlineVolume` L249
- class `OutlineVersionRecord` L273
- class `OutlineChangeEvent` L300
- class `DriftReport` L317
- class `GenerationStrategy` L336
- class `EnhancementStrategy` L377
- class `QualityEvaluationStrategy` L402
- class `OutlinePipelinePlugin` L434
- class `UnifiedOutlinePipeline` L547
- def `is_valid_state_transition` L534
- def `get_outline_pipeline` L3336
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- atomic_write
- log_compat
- safe_utils
- setting_unified_repository
- validation

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_extreme_boundary_stress.py
- core/tests/test_p2_middle_stage.py
