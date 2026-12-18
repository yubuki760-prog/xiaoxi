# 模块卡 · core/plan_numeric_policy

> 源: `core/plan_numeric_policy.py` · 452 行 · 卡生成于 mtime 1797499273
> 职责: 计划数值唯一策略：来源优先级、显式集合与 ROUND_HALF_UP 派生。

## 入口符号（行号定位用，禁止整读源码）
- class `NormalizedNumericValue` L35
- class `PlanNumericResult` L45
- class `PlanNumericInputError` L79
- def `_safe_positive` L60
- def `_to_exact_decimal` L83
- def `_parse_explicit_int` L94
- def `explicit_word_target` L107
- def `_half_up` L120
- def `numeric_inputs_from_dict` L127
- def `_apply_keyword_overrides` L148
- def `_has_source_records` L154
- def `_default_explicit_sources` L161
- def `_keyword_inputs` L170
- def `resolve_numeric_fields` L184
- def `_classify_inputs` L261
- def `_provisional_width` L275
- def `_resolve_width` L287
- def `_derive_product_values` L322
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- plan_revision_service
- project_creation_service
- word_count_demand_consumption

## 它依赖的 core 模块
- writing_constants

## 读取的配置键
- （无）

## 相关测试
- tests/test_plan_numeric_policy.py
- tests/test_plan_revision_service.py
- tests/test_plan_revision_word_target_validation.py
