# 模块卡 · core/validation

> 源: `core/validation.py` · 940 行 · 卡生成于 mtime 1797426484
> 职责: 统一验证体系（Unified Validation System）

## 入口符号（行号定位用，禁止整读源码）
- class `IssueSeverity` L28
- class `IssueCategory` L35
- class `ValidationIssue` L48
- class `ValidationResult` L70
- class `StringValidator` L515
- class `IntValidator` L565
- class `ListValidator` L604
- class `DictValidator` L643
- class `EnumValidator` L688
- class `QualityIssueRecord` L763
- class `InputQualityTracker` L773
- class `ValidationMode` L908
- def `_none_validation_result` L169
- def `_normalize_string` L195
- def `_add_length_issues` L240
- def `_normalize_int` L280
- def `_apply_int_range` L326
- def `_normalize_list` L391
- def `_add_list_item_type_warning` L409
- def `_add_required_keys_issue` L433
- def `_parse_enum` L452
- def `_unknown_enum_result` L482
- def `validate_string` L918
- def `validate_int` L923
- def `validate_list` L928
- def `validate_dict` L933
- def `validate_enum` L938
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- setting_repository_card_mixin
- setting_unified_repository
- unified_outline_compat_mixin
- unified_outline_pipeline

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_extreme_boundary_stress.py
- tests/test_outline_chapter_provenance.py
- tests/test_project_template_input_resilience.py
- tests/test_self_patch_gate.py
- tests/test_validation_input_edge_resilience.py
