# 模块卡 · core/setting_consistency_auditor

> 源: `core/setting_consistency_auditor.py` · 592 行 · 卡生成于 mtime 1797412367
> 职责: 设定一致性审计器（Setting Consistency Auditor）

## 入口符号（行号定位用，禁止整读源码）
- class `Severity` L37
- class `ConsistencyIssue` L45
- class `AuditResult` L57
- class `SettingConsistencyAuditor` L96
- def `_normalize_setting_card` L83
- def `_fact_money_value` L477
- def `_fact_money_tokens` L490
- def `_amount_chain_linked` L499
- def `_amount_unit_location` L509
- def `_amount_candidate_item` L523
- def `_amount_evidence` L540
- def `_amount_chapter_finding` L549
- def `amount_revision_candidates` L566
- def `get_setting_consistency_auditor` L587

## 调用方（谁 import 它）
- book_narrative_candidates
- coherence_audit_scheduler
- quality_assurance_pipeline

## 它依赖的 core 模块
- fact_candidate_contract
- log_compat
- person_name_candidate_filter
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_extended_import_cycles.py
- tests/test_fact_candidate_contract.py
- tests/test_name_drift_precision.py
- tests/test_setting_consistency_auditor_resilience.py
