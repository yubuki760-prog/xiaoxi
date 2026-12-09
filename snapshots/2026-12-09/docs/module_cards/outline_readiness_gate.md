# 模块卡 · core/outline_readiness_gate

> 源: `core/outline_readiness_gate.py` · 524 行 · 卡生成于 mtime 1796326318
> 职责: 【给后来者，重要！】引擎2：大纲就绪门禁（Outline Readiness Gate）

## 入口符号（行号定位用，禁止整读源码）
- class `GateResult` L64
- def `_is_usable_manager` L91
- def `_log_with` L105
- def `_eor_prepare_task_id` L111
- def `_eor_backfill_manager` L126
- def `_eor_ensure_outline` L139
- def `_eor_extend_if_needed` L172
- def `_eor_check_coverage` L195
- def `_eor_final_action` L223
- def `ensure_outline_ready` L233
- def `_pick_manager` L335
- def `_resolve_manager` L342
- def `_sync_project_dir` L383
- def `_safe_get_outline` L414
- def `_generate_outline` L427
- def `_required_chapters` L478
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_generation_pipeline_mixin
- health_check

## 它依赖的 core 模块
- authoritative_path_engine
- config
- fallback_trace
- outline_manager

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
