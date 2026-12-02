# 模块卡 · core/outline_manager

> 源: `core/outline_manager.py` · 4173 行 · 卡生成于 mtime 1796042544
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `InvalidIdentifierError` L69
- class `OutlineManager` L72

## 调用方（谁 import 它）
- ai_controller
- ai_controller_patch
- outline_readiness_gate
- tests.test_round5_regressions

## 它依赖的 core 模块
- atomic_write
- authoritative_path_engine
- config
- creative_autonomy_charter
- director_enhancement_engine
- dynamic_genre_adapter
- event_emit_mixin
- fallback_trace
- hierarchical_outline_engine
- llm_utils

## 读取的配置键
- `AUTO_BACKUP_ENABLED`
- `AUTO_SAVE_INTERVAL_SECONDS`
- `CHAPTERS_PER_VOLUME`
- `ENABLE_HIERARCHICAL_OUTLINE`
- `KNOWLEDGE_BASE_DIR`
- `MAX_BACKUP_COUNT`
- `MAX_JSON_TOKENS`
- `NOVEL_PROJECTS_DIR`
- `OUTLINE_DIR_NAME`
- `POWER_OUTLINE_TIER`

## 相关测试
- tests/test_ai_controller_arc_routing.py
- tests/test_c1_atomic_write_json_dry.py
- tests/test_cross_step_compatibility_matrix.py
- tests/test_full_feature_implementation_matrix.py
- tests/test_plot_arc_flexibility.py
