# 模块卡 · core/book_final_audit

> 源: `core/book_final_audit.py` · 844 行 · 卡生成于 mtime 1796794573
> 职责: 全书终审编排：五项检查显式 executed/skipped/unverified，只报告不回改。

## 入口符号（行号定位用，禁止整读源码）
- class `AuditResult` L27
- class `_CoherenceDimensionAudit` L324
- def `run_full_audit` L42
- def `_run_audit_check` L68
- def `_record_audit_success` L92
- def `_merge_audit_payload` L103
- def `load_audit_chapters` L112
- def `run_project_audit` L131
- def `_prepare_project_audit` L166
- def `_project_audit_preparation_failure` L188
- def `_attach_chapter_problems` L197
- def `_append_planned_audit_missing` L225
- def `_audit_discovered_last` L249
- def `_classify_audit_chapters` L256
- def `_append_unaccepted_audit_chapter` L270
- def `_is_formal_audit_chapter` L280
- def `build_default_handlers` L290
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_chapter_actions_mixin
- ai_controller_helpers
- audit_freshness
- book_run_adapter

## 它依赖的 core 模块
- audit_freshness
- book_export_service
- book_narrative_candidates
- chapter_continuity_prompt
- character_timeline_entries
- first_paragraph_hook_engine
- foreshadowing_payoff_manager
- narrative_coherence_engine
- narrative_pacing_analyzer
- path_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_audit_score_scope.py
- tests/test_book_final_audit.py
- tests/test_book_narrative_candidates.py
- tests/test_core_fortress_snapshot.py
- tests/test_long_form_audit_layers.py
