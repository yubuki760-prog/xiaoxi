# 模块卡 · core/quality_envelope

> 源: `core/quality_envelope.py` · 99 行 · 卡生成于 mtime 1797014099
> 职责: 质检 envelope 持久化字段收敛：报告、事件、章节 JSON 共用同一出口。

## 入口符号（行号定位用，禁止整读源码）
- def `_list_field` L18
- def `_apply_legacy_coverage_marker` L23
- def `_finalize_persisted_scores` L36
- def `persisted_quality_values` L48
- def `normalize_quality_envelope` L77

## 调用方（谁 import 它）
- chapter_application_service

## 它依赖的 core 模块
- quality_coverage

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_acceptance_payload.py
- tests/test_quality_check_envelope.py
- tests/test_quality_legacy_envelope_coverage.py
- tests/test_quality_report_trust.py
