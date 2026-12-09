# 模块卡 · core/ai_controller_helpers

> 源: `core/ai_controller_helpers.py` · 2316 行 · 卡生成于 mtime 1796661540
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `AIControllerHelperMixin` L295
- def `_gcb_service_adapter` L23
- def `_or_default` L29
- def `_plan_total_chapters` L34
- def `_plan_genre_tags` L44
- def `_resolve_project_dir_from_filepath` L53
- def `_resolve_gcb_final_quality` L73
- def `_commit_gcb_if_accepted` L81
- def `_record_gcb_chapter_progress` L112
- def `_ensure_gcb_chapter_state` L131
- def `_commit_arc_chapter` L139
- def `_bf_missing_completed_chapters` L165
- def `_gcb_generate_with_refusals` L191
- def `_gcb_persist_quality_audit_only` L221
- def `_gcb_rejected_result` L233
- def `opening_rewrite_budget` L250
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- chapter_application_service
- chapter_quality_gateway

## 它依赖的 core 模块
- authoritative_path_engine
- book_final_audit
- book_run
- book_run_adapter
- chapter_application_service
- chapter_generation_commit
- chapter_persistence_subscriber
- chapter_quality_gateway
- chapter_state_store
- character_arc_tracker

## 读取的配置键
- `ARC_GENERATION_ENABLED`
- `CHARACTER_FILE`
- `CHARACTER_GROWTH_ENABLED`
- `CONFLICT_FILE`
- `HEALTH_CHECK_AUTO_REGENERATE`
- `HEALTH_CHECK_INTERVAL_CHAPTERS`
- `HEALTH_CHECK_STRICT_MODE`
- `INTERNAL_LOG_ENABLED`
- `PLOT_FLOW_ENGINE_ENABLED`
- `PROFESSIONAL_LOG_ENABLED`

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_ac6_quality_entry_parity.py
- tests/test_architecture_contract.py
- tests/test_arc_range_guard.py
- tests/test_book_run_adapter.py
