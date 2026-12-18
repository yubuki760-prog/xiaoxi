# 模块卡 · core/quality_report_rendering

> 源: `core/quality_report_rendering.py` · 196 行 · 卡生成于 mtime 1796791860
> 职责: 质检 JSON/Markdown 同源分级与渲染。

## 入口符号（行号定位用，禁止整读源码）
- def `_split_issues` L10
- def `_not_evaluated_item` L22
- def `_failed_check_label` L30
- def `_append_labels` L36
- def `_append_not_evaluated` L41
- def `_coverage_note` L59
- def `_advisories` L68
- def `_finding_prefix` L72
- def `_finding_details` L78
- def `_finding_text` L84
- def `_structured_findings` L93
- def `_unevaluated` L100
- def `_nonempty_strings` L108
- def `quality_report_sections` L112
- def `_header_score_lines` L128
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_persistence_service
- chapter_quality_report_payload

## 它依赖的 core 模块
- quality_annotations
- quality_coverage
- quality_report_dimensions
- quality_report_provenance

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_legacy_envelope_coverage.py
- tests/test_quality_report_contract.py
- tests/test_quality_report_views.py
- tests/test_task6_arc_quality.py
