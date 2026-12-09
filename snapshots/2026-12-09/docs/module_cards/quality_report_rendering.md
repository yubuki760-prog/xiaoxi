# 模块卡 · core/quality_report_rendering

> 源: `core/quality_report_rendering.py` · 199 行 · 卡生成于 mtime 1796723839
> 职责: 质检 JSON/Markdown 同源分级与渲染。

## 入口符号（行号定位用，禁止整读源码）
- def `_split_issues` L10
- def `_not_evaluated_item` L22
- def `_failed_check_label` L30
- def `_append_labels` L36
- def `_append_not_evaluated` L41
- def `_coverage_note` L53
- def `_advisories` L62
- def `_finding_prefix` L66
- def `_finding_details` L72
- def `_finding_text` L78
- def `_structured_findings` L87
- def `_unevaluated` L94
- def `_nonempty_strings` L102
- def `quality_report_sections` L106
- def `_header_score_lines` L122
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_persistence_subscriber

## 它依赖的 core 模块
- quality_report_dimensions

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_report_contract.py
- tests/test_quality_report_trust.py
- tests/test_task6_arc_quality.py
