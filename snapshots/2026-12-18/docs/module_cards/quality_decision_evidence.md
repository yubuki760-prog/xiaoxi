# 模块卡 · core/quality_decision_evidence

> 源: `core/quality_decision_evidence.py` · 103 行 · 卡生成于 mtime 1797534375
> 职责: Quality-gate disposition for incomplete coverage and unresolved evidence.

## 入口符号（行号定位用，禁止整读源码）
- def `apply_evidence_disposition` L18
- def `_non_benign_unevaluated_rows` L53
- def `finalize_decision_flags` L72

## 调用方（谁 import 它）
- chapter_quality_decision
- chapter_quality_gateway_rewrite

## 它依赖的 core 模块
- outline_required_results
- quality_coverage
- quality_decision_required_results
- quality_fallback
- quality_rewrite_disposition

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_evaluation_repair_disposition.py
