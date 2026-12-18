# 模块卡 · core/chapter_quality_decision

> 源: `core/chapter_quality_decision.py` · 189 行 · 卡生成于 mtime 1797534618
> 职责: 章节质量裁决：分数/阈值解析、最终处置与唯一解释口径 evaluate_chapter_quality。

## 入口符号（行号定位用，禁止整读源码）
- class `QualityDecision` L19
- def `_quality_score` L44
- def `_retry_threshold` L61
- def `_apply_legacy_failed_signal` L73
- def `_quality_status` L88
- def `_apply_mechanical_acceptance` L100
- def `_finalize_quality_action` L107
- def `evaluate_chapter_quality` L126

## 调用方（谁 import 它）
- chapter_quality_gateway

## 它依赖的 core 模块
- adjacent_chapter_review
- chapter_prose_view
- chapter_revision_action_policy
- config
- outline_boundary_review
- quality_decision_evidence
- quality_dimension_registry
- quality_fallback
- quality_legacy_evidence_review
- quality_mechanical_acceptance

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_quality_decision.py
