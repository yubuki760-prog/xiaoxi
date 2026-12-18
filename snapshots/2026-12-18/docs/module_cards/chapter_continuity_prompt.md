# 模块卡 · core/chapter_continuity_prompt

> 源: `core/chapter_continuity_prompt.py` · 78 行 · 卡生成于 mtime 1797142674
> 职责: 上章衔接提示与跨章连续性候选。

## 入口符号（行号定位用，禁止整读源码）
- def `_evidence` L10
- def `_body_subject` L14
- def `_body_signals` L21
- def `_body_sides` L32
- def `_drift_pair` L46
- def `_name_drift` L52
- def `semantic_continuity_candidates` L58
- def `merge_semantic_findings` L69

## 调用方（谁 import 它）
- book_final_audit

## 它依赖的 core 模块
- audit_finding_evidence
- book_narrative_candidates
- chapter_continuity_brief
- chapter_name_drift
- quality_density_findings

## 读取的配置键
- （无）

## 相关测试
- tests/test_identity_continuity_findings.py
- tests/test_name_drift_precision.py
