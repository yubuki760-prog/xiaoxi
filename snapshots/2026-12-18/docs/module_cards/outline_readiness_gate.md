# 模块卡 · core/outline_readiness_gate

> 源: `core/outline_readiness_gate.py` · 597 行 · 卡生成于 mtime 1797241995
> 职责: 【给后来者，重要！】引擎2：大纲就绪门禁（Outline Readiness Gate）

## 入口符号（行号定位用，禁止整读源码）
- class `GateResult` L65
- def `_is_usable_manager` L92
- def `_log_with` L106
- def `_eor_prepare_task_id` L112
- def `_eor_backfill_manager` L127
- def `_eor_ensure_outline` L140
- def `_eor_extend_if_needed` L173
- def `_eor_check_coverage` L196
- def `_eor_final_action` L224
- def `_outline_required_field_score` L234
- def `_outline_score_int` L239
- def `_outline_chapter_count_score` L248
- def `_outline_chapter_completeness_score` L258
- def `_outline_constraint_score` L269
- def `score_outline_structure` L286
- def `ensure_outline_ready` L297
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_generation_pipeline_mixin
- health_check
- quality_dimension_scoring_mixin

## 它依赖的 core 模块
- authoritative_path_engine
- config
- fallback_trace
- outline_confirmation_guard
- outline_manager

## 读取的配置键
- （无）

## 相关测试
- tests/test_outline_confirmation_quality_gate.py
- tests/test_outline_readiness_score_integrity.py
- tests/test_outline_reconciliation_gateway_wiring.py
