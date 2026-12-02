# 模块卡 · core/project_state_manager

> 源: `core/project_state_manager.py` · 1368 行 · 卡生成于 mtime 1791907637
> 职责: 🌟 项目状态管理器 (ProjectStateManager) — 单一真相源架构 V2.0

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectStatus` L70
- class `SelfHealLevel` L229
- class `ProjectState` L240
- class `ProjectStateManager` L311
- def `get_project_state_manager` L1233
- def `inject_compat_layer_into_controller` L1241

## 调用方（谁 import 它）
- ai_controller
- tests.test_p2_back_stage

## 它依赖的 core 模块
- authoritative_path_engine
- fallback_trace
- log_compat
- paths
- safe_exceptions
- unified_state_sync

## 读取的配置键
- （无）

## 相关测试
- tests/test_extreme_boundary_stress.py
- tests/test_historical_regression_mutex_matrix.py
- tests/test_runtime_guard_selftest.py
- core/tests/test_p2_back_stage.py
