# 模块卡 · core/world_state_manager

> 源: `core/world_state_manager.py` · 1419 行 · 卡生成于 mtime 1796811887
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `WorldStateManager` L28

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- chapter_writing_planner
- unified_world_state_service

## 它依赖的 core 模块
- authoritative_path_engine
- config
- dynamic_worldview_engine
- event_emit_mixin
- fallback_layer
- log_compat
- reasoning_engine
- safe_exceptions
- safe_utils
- worldview_contract

## 读取的配置键
- `CHARACTER_FILE`
- `WORLD_FILE`

## 相关测试
- tests/test_character_arc_tracker.py
- tests/test_historical_regression_mutex_matrix.py
- tests/test_state_sync_boundaries.py
