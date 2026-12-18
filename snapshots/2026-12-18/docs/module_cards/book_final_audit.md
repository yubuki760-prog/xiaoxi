# 模块卡 · core/book_final_audit

> 源: `core/book_final_audit.py` · 794 行 · 卡生成于 mtime 1797516644
> 职责: 全书终审编排：五项检查显式 executed/skipped/unverified，只报告不回改。

## 入口符号（行号定位用，禁止整读源码）
- class `AuditResult` L43
- class `_CoherenceDimensionAudit` L343
- def `run_full_audit` L58
- def `_run_audit_check` L84
- def `_record_audit_success` L108
- def `_merge_audit_payload` L121
- def `run_project_audit` L131
- def `_prepare_project_audit` L173
- def `_project_audit_preparation_failure` L195
- def `_attach_chapter_problems` L204
- def `_append_planned_audit_missing` L232
- def `_known_missing_numbers` L250
- def `_planned_missing_entries` L257
- def `_audit_discovered_last` L267
- def `_classify_audit_chapters` L274
- def `_append_unaccepted_audit_chapter` L288
- def `_is_formal_audit_chapter` L298
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_chapter_actions_mixin
- ai_controller_helpers
- book_run_adapter

## 它依赖的 core 模块
- audit_evidence_locator
- audit_finding_evidence
- audit_review_queue
- book_audit_chapter_loader
- book_ending_audit
- book_export_service
- book_final_audit_foreshadow
- book_narrative_candidates
- chapter_continuity_prompt
- character_timeline_entries

## 读取的配置键
- （无）

## 相关测试
- tests/test_audit_evidence_locator.py
- tests/test_audit_finding_evidence.py
- tests/test_audit_review_queue.py
- tests/test_book_audit_chapter_loader.py
- tests/test_book_audit_freshness.py
