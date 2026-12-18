# 模块卡 · core/freeform_task_models

> 源: `core/freeform_task_models.py` · 543 行 · 卡生成于 mtime 1797000727
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `TaskType` L57
- class `ExecutionMode` L137
- class `TaskStatus` L178
- class `TaskPriority` L214
- class `DifficultyLevel` L235
- class `TaskContext` L259
- class `SubTask` L304
- class `TaskExecutionPlan` L345
- class `TaskResult` L406
- class `FreeformTask` L451
- def `_require_mapping` L10
- def `_normalize_enum` L16
- def `_validate_task_id` L33
- def `_restore_int_enum` L39
- def `_restore_nested_task_fields` L48
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_demand_support
- freeform_prompt_planning_mixin
- freeform_task_analysis
- freeform_task_estimation_mixin
- freeform_task_planner

## 它依赖的 core 模块
- plan_manifest
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_event_bus_wal_json.py
- tests/test_freeform_prompt_input_resilience.py
- tests/test_freeform_writing_task_contract.py
- tests/test_legacy_freeform_task_identity.py
