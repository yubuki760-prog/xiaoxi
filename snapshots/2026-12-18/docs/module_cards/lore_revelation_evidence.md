# 模块卡 · core/lore_revelation_evidence

> 源: `core/lore_revelation_evidence.py` · 359 行 · 卡生成于 mtime 1797343239
> 职责: 设定揭露节奏的权威来源与证据裁决；不替模型猜测“第几章该揭露”。

## 入口符号（行号定位用，禁止整读源码）
- def `attach_lore_plan` L14
- def `_planned_chapter_number` L25
- def `_future_chapter_revelations` L32
- def `_future_truth_revelations` L46
- def `future_outline_revelations` L61
- def `_normalize` L69
- def `_tokens` L73
- def `_aspect_groups` L101
- def `_subject_terms` L108
- def `_boundary_matches` L119
- def `boundary_supports_claim` L132
- def `quoted_evidence` L145
- def `_quote_key` L154
- def `claim_has_text_evidence` L158
- def `quote_supports_aspects` L177
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- lore_revelation_review
- quality_ai_consistency_mixin
- quality_check_envelope
- quality_claim_evidence
- quality_context_assembler
- quality_inspector
- quality_lore_state_changes
- world_revelation_review

## 它依赖的 core 模块
- lore_plan_context
- lore_unverified_findings_support

## 读取的配置键
- （无）

## 相关测试
- tests/test_lore_evidence_collection_context.py
- tests/test_lore_plan_context_malformed.py
- tests/test_lore_revelation_evidence.py
- tests/test_lore_unverified_feedback.py
- tests/test_pronoun_evidence_regression.py
