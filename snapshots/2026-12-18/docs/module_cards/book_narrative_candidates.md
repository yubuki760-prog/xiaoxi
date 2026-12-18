# 模块卡 · core/book_narrative_candidates

> 源: `core/book_narrative_candidates.py` · 131 行 · 卡生成于 mtime 1797142133
> 职责: 把弧光、重复与跨章文本信号汇总为可审计候选，不冒充全文事实验收。

## 入口符号（行号定位用，禁止整读源码）
- def `character_arc_candidates` L11
- def `evidence_units` L48
- def `_character_names` L66
- def `merge_fact_candidates` L81
- def `cross_chapter_fact_candidates` L101

## 调用方（谁 import 它）
- book_final_audit
- chapter_continuity_prompt
- continuity_temporal_candidates

## 它依赖的 core 模块
- audit_finding_evidence
- character_arc_tracker
- character_timeline_entries
- fact_candidate_contract
- identity_continuity_check
- setting_consistency_auditor

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_fact_evidence.py
- tests/test_book_narrative_candidates.py
- tests/test_extended_import_cycles.py
- tests/test_fact_candidate_contract.py
