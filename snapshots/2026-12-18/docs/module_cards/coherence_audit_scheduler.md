# 模块卡 · core/coherence_audit_scheduler

> 源: `core/coherence_audit_scheduler.py` · 612 行 · 卡生成于 mtime 1791751474
> 职责: 连贯性审计调度引擎（Coherence Audit Scheduler, CAS）

## 入口符号（行号定位用，禁止整读源码）
- class `AuditLevel` L64
- class `AuditRecord` L72
- class `CoherenceAuditScheduler` L156
- def `_normalize_severity` L124
- def `get_coherence_audit_scheduler` L585

## 调用方（谁 import 它）
- tests.test_round5_regressions

## 它依赖的 core 模块
- config
- fallback_trace
- narrative_coherence_engine
- quality_assurance_pipeline
- setting_consistency_auditor

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_arc_routing.py
- tests/test_book_run_finalize.py
- tests/test_coherence_audit_fingerprint_wiring.py
- tests/test_coherence_audit_quality_wiring.py
- core/tests/test_round5_regressions.py
