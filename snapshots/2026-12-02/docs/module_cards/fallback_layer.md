# 模块卡 · core/fallback_layer

> 源: `core/fallback_layer.py` · 558 行 · 卡生成于 mtime 1791624627
> 职责: 统一降级接入层（Unified Degradation Access Layer, UDAL）

## 入口符号（行号定位用，禁止整读源码）
- def `safe_call` L110
- def `safe_call_decorator` L185
- def `safe_json` L209
- def `safe_parse_json` L229
- def `get_global_ccs` L244
- def `context_guard` L254
- def `record_context_module` L267
- def `get_global_qft` L289
- def `quality_check` L299
- def `record_quality_issue` L319
- def `get_quality_report` L325
- def `llm_cascade` L336
- def `get_system_degradation_status` L379
- def `get_full_diagnostic_report` L406
- def `enhance_module` L450
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- hierarchical_outline_engine
- world_state_manager

## 它依赖的 core 模块
- ai_controller_cdt
- capability_degradation
- chapter_generation_cascade
- context_builder_ccs
- context_completeness
- llm_cascade
- quality_fallback
- robust_parser

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
