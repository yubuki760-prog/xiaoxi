# 模块卡 · core/setting_card_manager

> 源: `core/setting_card_manager.py` · 2272 行 · 卡生成于 mtime 1792331462
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `SettingCardManager` L211
- def `_get_semantic_category` L71
- def `_get_ga_scm` L148
- def `_safe_name` L166
- def `_as_list` L173
- def `_atomic_write_json` L181

## 调用方（谁 import 它）
- ai_controller
- context_builder
- quality_inspector
- quality_scoring_rules
- tests.test_p2_back_stage

## 它依赖的 core 模块
- anachronism_filter
- atomic_write
- config
- creative_adaptive_engine
- event_emit_mixin
- fallback_trace
- genre_awareness
- json_utils
- log_compat
- narrative_contract

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_card_processor_wiring.py
- tests/test_cross_step_compatibility_matrix.py
- tests/test_extreme_boundary_stress.py
- tests/test_historical_regression_mutex_matrix.py
