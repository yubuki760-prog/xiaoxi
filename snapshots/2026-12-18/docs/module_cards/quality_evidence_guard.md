# 模块卡 · core/quality_evidence_guard

> 源: `core/quality_evidence_guard.py` · 155 行 · 卡生成于 mtime 1797356967
> 职责: 质量处罚的正文证据核验：虚构引文不得扣分或触发错误重写。

## 入口符号（行号定位用，禁止整读源码）
- def `bind_chapter_content` L33
- def `consume_chapter_content` L38
- def `_record_refuted_finding` L45
- def `_refuted_quote_reason` L57
- def `_append_unverified` L71
- def `_missing_quote_result` L79
- def `evidence_missing` L95
- def `_quarantine_dimension_feedback` L128
- def `apply_evidence_conflict` L138

## 调用方（谁 import 它）
- forbidden_claim_semantics
- quality_claim_evidence
- quality_parse_penalties
- quality_score_finalization
- quality_scoring_rules
- quality_setting_penalties

## 它依赖的 core 模块
- quality_claim_semantics
- quality_quote_evidence
- quality_semantic_quote_review

## 读取的配置键
- （无）

## 相关测试
- tests/test_pronoun_identity_evidence.py
- tests/test_quality_evidence_guard.py
