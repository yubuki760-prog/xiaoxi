# 模块卡 · core/continuity_candidate_audit

> 源: `core/continuity_candidate_audit.py` · 177 行 · 卡生成于 mtime 1797510373
> 职责: 把正文连续性候选挂到既有 timeline/characters 终审维度。

## 入口符号（行号定位用，禁止整读源码）
- def `_character_names` L17
- def `_identity` L31
- def `_knowledge_binding_valid` L60
- def `_claim_has_nearby_term` L76
- def `_planned_message_time` L89
- def `_review_context_candidates` L98
- def `_finding_filter_reason` L116
- def `attach_continuity_candidates` L125

## 调用方（谁 import 它）
- book_final_audit

## 它依赖的 core 模块
- audit_finding_evidence
- chapter_continuity_candidates
- chapter_fact_candidates

## 读取的配置键
- （无）

## 相关测试
- tests/test_continuity_candidate_audit.py
