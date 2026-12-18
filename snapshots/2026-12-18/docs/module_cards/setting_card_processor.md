# 模块卡 · core/setting_card_processor

> 源: `core/setting_card_processor.py` · 913 行 · 卡生成于 mtime 1796914707
> 职责: 设定卡片智能处理器 (Setting Card Processor) — V8.1

## 入口符号（行号定位用，禁止整读源码）
- class `SettingCardProcessor` L256
- def `_atomic_write_json` L75
- def `_safe_load_json` L82
- def `_card_id` L100
- def `_card_type` L104
- def `_card_name` L108
- def `_card_summary` L112
- def `_card_importance` L117
- def `_clamp_priority` L124
- def `_should_update` L136
- def `_relevance_score` L150
- def `_truncate` L167
- def `_join_list` L183
- def `_call_llm_for_analysis` L192
- def `_build_cards_summary` L228
- def `_build_task_plan_summary` L239
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_generator
- setting_card_manager

## 它依赖的 core 模块
- atomic_write
- config
- json_utils
- log_compat
- project_layout
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_sites_b2bii.py
- tests/test_card_processor_wiring.py
- tests/test_legacy_card_context_budget.py
- tests/test_on_demand_layout_contract.py
