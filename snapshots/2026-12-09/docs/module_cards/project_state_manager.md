# 模块卡 · core/project_state_manager

> 源: `core/project_state_manager.py` · 1784 行 · 卡生成于 mtime 1796544468
> 职责: 🌟 项目状态管理器 (ProjectStateManager) — 单一真相源架构 V2.0

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectStatus` L77
- class `SelfHealLevel` L236
- class `RecoveryPrivilege` L246
- class `TransitionCommand` L258
- class `TransitionResult` L276
- class `ProjectState` L308
- class `ProjectStateManager` L389
- def `get_project_state_manager` L1691
- def `inject_compat_layer_into_controller` L1699

## 调用方（谁 import 它）
- ai_controller
- ai_controller_component_init_mixin
- ai_controller_intent_state_mixin
- ai_controller_outline_actions_mixin
- ai_controller_project_state_mixin
- state_manager
- task_planner
- tests.test_p2_back_stage

## 它依赖的 core 模块
- authoritative_path_engine
- fallback_trace
- log_compat
- paths
- safe_exceptions
- safe_utils
- unified_state_sync

## 读取的配置键
- （无）

## 相关测试
- tests/test_architecture_characterization.py
- tests/test_extreme_boundary_stress.py
- tests/test_historical_regression_mutex_matrix.py
- tests/test_project_creation_service.py
- tests/test_psm_command_service.py
