# 模块卡 · core/plan_numeric_policy

> 源: `core/plan_numeric_policy.py` · 393 行 · 卡生成于 mtime 1796384419
> 职责: 计划数值唯一策略：来源优先级、显式集合与 ROUND_HALF_UP 派生。

## 入口符号（行号定位用，禁止整读源码）
- class `NormalizedNumericValue` L29
- class `PlanNumericResult` L39
- def `_safe_positive` L54
- def `_half_up` L62
- def `numeric_inputs_from_dict` L68
- def `_apply_keyword_overrides` L89
- def `_has_source_records` L95
- def `_default_explicit_sources` L102
- def `_keyword_inputs` L111
- def `resolve_numeric_fields` L125
- def `_classify_inputs` L202
- def `_provisional_width` L216
- def `_resolve_width` L228
- def `_derive_product_values` L263
- def `_append_product_mismatch` L284
- def `_derived_width` L295
- def `_derive_chapters` L303
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_demand_helpers
- plan_revision_service
- project_creation_service

## 它依赖的 core 模块
- writing_constants

## 读取的配置键
- （无）

## 相关测试
- tests/test_plan_numeric_policy.py
- tests/test_plan_revision_service.py
