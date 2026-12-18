# 模块卡 · core/ai_controller_helpers

> 源: `core/ai_controller_helpers.py` · 2240 行 · 卡生成于 mtime 1797530543
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `AIControllerHelperMixin` L243
- def `_gcb_service_adapter` L37
- def `_or_default` L43
- def `_resolve_gcb_final_quality` L55
- def `_commit_gcb_if_accepted` L63
- def `_record_gcb_chapter_progress` L94
- def `_ensure_gcb_chapter_state` L113
- def `_commit_arc_chapter` L121
- def `_bf_missing_completed_chapters` L149
- def `_gcb_generate_with_refusals` L156
- def `_gcb_persist_quality_audit_only` L186
- def `_gcb_rejected_result` L198
- def `print_learning_suggestions` L218
- def `_clamp_arc_to_range` L225

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- arc_chapter_rewrite
- arc_outline_context
- arc_six_piece_persistence
- authoritative_path_engine
- batch_quality_summary
- book_final_audit
- book_run
- book_run_adapter
- chapter_application_service
- chapter_completion_evidence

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
- tests/test_arc_accepted_side_effects.py
- tests/test_arc_outline_fidelity.py
