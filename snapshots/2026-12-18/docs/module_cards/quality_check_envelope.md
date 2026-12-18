# 模块卡 · core/quality_check_envelope

> 源: `core/quality_check_envelope.py` · 278 行 · 卡生成于 mtime 1797097706
> 职责: 旧检查项分数到统一 envelope 的真实性收口。

## 入口符号（行号定位用，禁止整读源码）
- def `_valid_numeric` L18
- def `_write_check_envelope` L23
- def `apply_check_envelope` L44
- def `_equivalent_check_source` L51
- def `_promote_one_check_dimension` L67
- def `promote_equivalent_check_dimensions` L92
- def `_read_comprehensive_analysis` L109
- def `_comprehensive_inputs` L130
- def `_write_comprehensive_result` L146
- def `_apply_comprehensive_score` L160
- def `_low_coverage` L172
- def `_has_no_evaluated_weight` L179
- def `_unverified_without_score` L183
- def `_set_low_coverage_status` L189
- def `_set_quality_status` L196
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- quality_inspector
- quality_scene_structure_check

## 它依赖的 core 模块
- lore_revelation_evidence
- quality_check_envelope_support
- quality_claim_evidence
- quality_comprehensive_merge
- quality_dimension_score
- quality_scoring_rules

## 读取的配置键
- （无）

## 相关测试
- tests/test_inspection_coverage.py
- tests/test_pronoun_evidence_regression.py
- tests/test_quality_check_envelope.py
- tests/test_quality_claim_evidence.py
- tests/test_quality_comprehensive_coverage.py
