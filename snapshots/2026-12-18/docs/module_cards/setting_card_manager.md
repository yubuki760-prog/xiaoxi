# 模块卡 · core/setting_card_manager

> 源: `core/setting_card_manager.py` · 2381 行 · 卡生成于 mtime 1797508228
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `SettingCardManager` L292
- def `_get_semantic_category` L156
- def `_recommended_minimum_cards` L168
- def `_genre_requires_deep_cards` L178
- def `_lore_card_category` L190
- def `_get_ga_scm` L223
- def `_safe_name` L247
- def `_as_list` L254
- def `_atomic_write_json` L262

## 调用方（谁 import 它）
- context_knowledge_injection_mixin
- project_creation_service
- quality_inspector
- quality_scoring_rules
- setting_identity_assets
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
- tests/test_c1_atomic_write_sites_b2bii.py
- tests/test_card_processor_wiring.py
- tests/test_character_assets_p1.py
- tests/test_cross_step_compatibility_matrix.py
- tests/test_extreme_boundary_stress.py
