# 模块卡 · core/audit_review_queue

> 源: `core/audit_review_queue.py` · 268 行 · 卡生成于 mtime 1797241609
> 职责: 多源终审告警的唯一复核队列：证据、新鲜度、人工裁决与覆盖缺口。

## 入口符号（行号定位用，禁止整读源码）
- def `_decision_path` L19
- def `_load_decisions` L23
- def `_chapter_number` L32
- def `_freshness_identity` L39
- def `_freshness` L48
- def `_new_row` L60
- def `_merge_evidence` L72
- def `_review_required_reason` L83
- def `_apply_decision` L97
- def `_add_finding` L111
- def `_queue_summary` L127
- def `build_review_queue` L139
- def `_coverage_row` L158
- def `_check_findings` L167
- def `_payload_findings` L179
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- book_final_audit

## 它依赖的 core 模块
- audit_finding_identity

## 读取的配置键
- （无）

## 相关测试
- tests/test_audit_review_queue.py
