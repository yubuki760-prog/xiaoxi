# 模块卡 · core/ai_controller_helpers

> 源: `core/ai_controller_helpers.py` · 1397 行 · 卡生成于 mtime 1796043191
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `AIControllerHelperMixin` L50
- def `print_learning_suggestions` L18

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- authoritative_path_engine
- config
- constants
- disk_cache_manager
- enhanced_event_bus
- intent_analyzer
- paths
- plot_flow_session
- project_layout
- prompt_manager

## 读取的配置键
- `ARC_GENERATION_ENABLED`
- `CHARACTER_FILE`
- `CHARACTER_GROWTH_ENABLED`
- `CONFLICT_FILE`
- `HEALTH_CHECK_AUTO_REGENERATE`
- `HEALTH_CHECK_INTERVAL_CHAPTERS`
- `HEALTH_CHECK_STRICT_MODE`
- `INTERNAL_LOG_ENABLED`
- `PLOT_FLOW_ENGINE_ENABLED`
- `PROFESSIONAL_LOG_ENABLED`

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_get_task_by_project_wiring.py
- tests/test_health_check_fix_plan_wiring.py
- tests/test_no_duplicate_definitions.py
- tests/test_opening_rewrite_loop.py
