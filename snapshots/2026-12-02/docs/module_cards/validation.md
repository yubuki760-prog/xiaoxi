# 模块卡 · core/validation

> 源: `core/validation.py` · 838 行 · 卡生成于 mtime 1791628422
> 职责: 统一验证体系（Unified Validation System）

## 入口符号（行号定位用，禁止整读源码）
- class `IssueSeverity` L28
- class `IssueCategory` L35
- class `ValidationIssue` L48
- class `ValidationResult` L70
- class `StringValidator` L169
- class `IntValidator` L273
- class `ListValidator` L397
- class `DictValidator` L491
- class `EnumValidator` L558
- class `QualityIssueRecord` L663
- class `InputQualityTracker` L673
- class `ValidationMode` L806
- def `validate_string` L816
- def `validate_int` L821
- def `validate_list` L826
- def `validate_dict` L831
- def `validate_enum` L836
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- setting_unified_repository
- unified_outline_pipeline

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_extreme_boundary_stress.py
- tests/test_self_patch_gate.py
