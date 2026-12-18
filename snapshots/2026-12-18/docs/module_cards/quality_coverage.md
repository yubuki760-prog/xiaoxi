# 模块卡 · core/quality_coverage

> 源: `core/quality_coverage.py` · 138 行 · 卡生成于 mtime 1797150538
> 职责: 评分覆盖率汇总与网关限制（从大文件拆出，单一事实源）。

## 入口符号（行号定位用，禁止整读源码）
- def `valid_dimension_weight` L10
- def `dimension_weight` L22
- def `invalid_dimension_weights` L26
- def `unknown_dimension_audit` L40
- def `as_dimension_dict` L47
- def `accumulate_weight` L51
- def `coverage_summary` L59
- def `legacy_coverage_marker` L75
- def `is_legacy_quality` L84
- def `_legacy_coverage_result` L94
- def `_coverage_threshold` L105
- def `coverage_gate` L114
- def `coverage_status` L135

## 调用方（谁 import 它）
- chapter_quality_gateway_rewrite
- quality_decision_evidence
- quality_decision_required_results
- quality_envelope
- quality_report_rendering
- quality_scoring_rules

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
