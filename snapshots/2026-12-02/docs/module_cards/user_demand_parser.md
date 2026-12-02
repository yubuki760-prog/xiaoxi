# 模块卡 · core/user_demand_parser

> 源: `core/user_demand_parser.py` · 3286 行 · 卡生成于 mtime 1791631521
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `DemandType` L41
- class `DemandComplexity` L57
- class `DemandStatus` L65
- class `ConfidenceLevel` L78
- class `DemandConstraint` L91
- class `DemandAction` L109
- class `DemandContext` L131
- class `ParsedDemand` L175
- class `UserDemandParser` L398
- def `_cn_to_int` L320
- def `parse_user_demand` L3206
- def `quick_classify_demand` L3217
- def `_self_test` L3229

## 调用方（谁 import 它）
- ai_controller
- tests.test_p2_front_stage

## 它依赖的 core 模块
- event_emit_mixin
- paths
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- core/tests/test_p2_front_stage.py
