# 模块卡 · core/setting_card_processor

> 源: `core/setting_card_processor.py` · 906 行 · 卡生成于 mtime 1792331475
> 职责: 设定卡片智能处理器 (Setting Card Processor) — V8.1

## 入口符号（行号定位用，禁止整读源码）
- class `SettingCardProcessor` L251
- def `_atomic_write_json` L74
- def `_safe_load_json` L81
- def `_card_id` L99
- def `_card_type` L103
- def `_card_name` L107
- def `_card_summary` L111
- def `_card_importance` L116
- def `_clamp_priority` L123
- def `_should_update` L135
- def `_relevance_score` L149
- def `_truncate` L166
- def `_join_list` L178
- def `_call_llm_for_analysis` L187
- def `_build_cards_summary` L223
- def `_build_task_plan_summary` L234
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_generator
- setting_card_manager

## 它依赖的 core 模块
- atomic_write
- config
- json_utils
- log_compat
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_card_processor_wiring.py
