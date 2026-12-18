# 模块卡 · core/freeform_task_planner

> 源: `core/freeform_task_planner.py` · 1489 行 · 卡生成于 mtime 1797000669
> 职责: 自由写作任务规划器（V7.15-1）。

## 入口符号（行号定位用，禁止整读源码）
- class `FreeformTaskPlanner` L154
- def `get_freeform_task_planner` L1466
- def `plan_freeform_writing_task` L1475

## 调用方（谁 import 它）
- ai_controller_demand_actions_mixin

## 它依赖的 core 模块
- enhanced_event_bus
- event_bus
- freeform_prompt_planning_mixin
- freeform_task_analysis
- freeform_task_estimation_mixin
- freeform_task_models
- paths
- plan_manifest
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_freeform_prompt_input_resilience.py
- tests/test_freeform_writing_task_contract.py
- tests/test_legacy_freeform_task_identity.py
