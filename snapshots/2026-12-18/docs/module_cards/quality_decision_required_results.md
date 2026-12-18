# 模块卡 · core/quality_decision_required_results

> 源: `core/quality_decision_required_results.py` · 95 行 · 卡生成于 mtime 1797406469
> 职责: 章纲关键结果在质量决策中的重试与未核实标记。

## 入口符号（行号定位用，禁止整读源码）
- def `apply_coverage_disposition` L12
- def `_missing_result_message` L28
- def `_without_missing_messages` L37
- def `_promote_missing_feedback` L41
- def `_pending_required_check` L66
- def `apply_required_results_disposition` L74

## 调用方（谁 import 它）
- quality_decision_evidence

## 它依赖的 core 模块
- quality_coverage
- quality_fallback

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_evaluation_repair_disposition.py
