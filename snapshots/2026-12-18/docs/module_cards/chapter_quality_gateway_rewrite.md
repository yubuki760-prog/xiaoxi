# 模块卡 · core/chapter_quality_gateway_rewrite

> 源: `core/chapter_quality_gateway_rewrite.py` · 167 行 · 卡生成于 mtime 1797412920
> 职责: 章节重写循环的证据、继续条件与停止审计判定。

## 入口符号（行号定位用，禁止整读源码）
- def `has_unclosed_evidence` L10
- def `should_continue` L39
- def `stop_reason` L49
- def `score_delta` L67
- def `assess_attempt` L73
- def `record_final_decision` L103
- def `mark_exhausted` L122
- def `record_attempt` L134
- def `apply_stop` L151

## 调用方（谁 import 它）
- chapter_application_service
- chapter_quality_gateway

## 它依赖的 core 模块
- chapter_rewrite_convergence
- quality_coverage
- quality_decision_evidence
- quality_fallback
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_evaluation_repair_disposition.py
- tests/test_quality_unverified_evidence_policy.py
- tests/test_rewrite_improvement_hard_guards.py
