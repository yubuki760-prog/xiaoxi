# 模块卡 · core/user_demand_models

> 源: `core/user_demand_models.py` · 307 行 · 卡生成于 mtime 1797006650
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `DemandType` L10
- class `DemandComplexity` L26
- class `DemandStatus` L34
- class `ConfidenceLevel` L47
- class `DemandConstraint` L56
- class `DemandAction` L74
- class `DemandContext` L114
- class `ParsedDemand` L158
- def `_context_int` L95
- def `_context_list` L102

## 调用方（谁 import 它）
- setting_mutation_service
- user_demand_action_mixin
- user_demand_analysis_mixin
- user_demand_parser
- user_demand_pattern_support

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_demand_real_cas_conflict.py
- tests/test_legacy_demand_context_shapes.py
- tests/test_plan_revision_service.py
- tests/test_setting_mutation_field_delete.py
- tests/test_user_demand_action_resilience.py
