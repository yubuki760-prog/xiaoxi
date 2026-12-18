# 模块卡 · core/audit_finding_evidence

> 源: `core/audit_finding_evidence.py` · 165 行 · 卡生成于 mtime 1797238450
> 职责: 终审候选的统一证据包装：逐条核对 quote，不把推断升级为确定事实。

## 入口符号（行号定位用，禁止整读源码）
- def `_chapter_map` L10
- def `_evidence_items` L23
- def `_locate_evidence_item` L30
- def `_chapter_number` L38
- def `_attach_evidence_list` L45
- def `_safe_chapter` L64
- def `_mark_ledger_without_quote` L71
- def `_plotline_hint_quote` L87
- def `_attach_planted_hint_evidence` L96
- def `attach_finding_evidence` L131
- def `attach_audit_result_evidence` L149

## 调用方（谁 import 它）
- book_final_audit
- book_narrative_candidates
- chapter_continuity_prompt
- continuity_candidate_audit

## 它依赖的 core 模块
- audit_evidence_locator

## 读取的配置键
- （无）

## 相关测试
- tests/test_audit_finding_evidence.py
- tests/test_ending_progress_audit.py
