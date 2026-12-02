# 模块卡 · core/dynamic_genre_adapter

> 源: `core/dynamic_genre_adapter.py` · 489 行 · 卡生成于 mtime 1791969363
> 职责: 动态题材适配器 - 筱溪写作系统 1.39.01

## 入口符号（行号定位用，禁止整读源码）
- class `DynamicGenreAdapter` L160
- def `_get_cache_path` L63
- def `_load_cached_config` L70
- def `_save_cached_config` L88
- def `get_dynamic_genre_adapter` L463
- def `get_genre_config` L472
- def `get_quality_weights` L477
- def `get_forbidden_words` L482
- def `get_writing_tips` L487

## 调用方（谁 import 它）
- ai_controller
- configurable_parameters
- deep_lore_expander
- outline_manager
- project_plan_builder
- quality_scoring_rules
- reader_experience_optimizer

## 它依赖的 core 模块
- json_utils
- llm_client
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_historical_regression_mutex_matrix.py
