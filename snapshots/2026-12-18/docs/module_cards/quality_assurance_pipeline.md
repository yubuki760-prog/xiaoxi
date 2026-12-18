# 模块卡 · core/quality_assurance_pipeline

> 源: `core/quality_assurance_pipeline.py` · 537 行 · 卡生成于 mtime 1797405195
> 职责: 质量保障流水线（Quality Assurance Pipeline）

## 入口符号（行号定位用，禁止整读源码）
- class `PipelineLayerResult` L55
- class `PipelineResult` L65
- class `QualityAssurancePipeline` L93
- def `get_quality_pipeline` L527
- def `reset_quality_pipeline` L534

## 调用方（谁 import 它）
- coherence_audit_scheduler

## 它依赖的 core 模块
- narrative_pacing_analyzer
- outline_enhancement_engine
- reconciliation_engine
- safe_utils
- setting_consistency_auditor
- setting_evolution_engine
- setting_relationship_engine

## 读取的配置键
- （无）

## 相关测试
- tests/test_coherence_audit_quality_wiring.py
- tests/test_quality_assurance_pipeline_resilience.py
- tests/test_quality_missing_score_semantics.py
- tests/test_unbound_and_plot_category.py
