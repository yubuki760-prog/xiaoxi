# 模块卡 · core/validation

> 源: `core/validation.py` · 900 行 · 卡生成于 mtime 1796533073
> 职责: 统一验证体系（Unified Validation System）

## 入口符号（行号定位用，禁止整读源码）
- class `IssueSeverity` L28
- class `IssueCategory` L35
- class `ValidationIssue` L48
- class `ValidationResult` L70
- class `StringValidator` L477
- class `IntValidator` L527
- class `ListValidator` L566
- class `DictValidator` L605
- class `EnumValidator` L650
- class `QualityIssueRecord` L725
- class `InputQualityTracker` L735
- class `ValidationMode` L868
- def `_none_validation_result` L169
- def `_normalize_string` L195
- def `_add_length_issues` L228
- def `_normalize_int` L255
- def `_apply_int_range` L301
- def `_normalize_list` L353
- def `_add_list_item_type_warning` L371
- def `_add_required_keys_issue` L395
- def `_parse_enum` L414
- def `_unknown_enum_result` L444
- def `validate_string` L878
- def `validate_int` L883
- def `validate_list` L888
- def `validate_dict` L893
- def `validate_enum` L898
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
- tests/test_self_patch_gate.py
