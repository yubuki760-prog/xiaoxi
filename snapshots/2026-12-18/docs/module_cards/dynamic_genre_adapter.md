# 模块卡 · core/dynamic_genre_adapter

> 源: `core/dynamic_genre_adapter.py` · 531 行 · 卡生成于 mtime 1797097652
> 职责: 动态题材适配器 - 筱溪写作系统 1.39.01

## 入口符号（行号定位用，禁止整读源码）
- class `DynamicGenreAdapter` L164
- def `_get_cache_path` L67
- def `_load_cached_config` L74
- def `_save_cached_config` L92
- def `get_dynamic_genre_adapter` L505
- def `get_genre_config` L514
- def `get_quality_weights` L519
- def `get_forbidden_words` L524
- def `get_writing_tips` L529

## 调用方（谁 import 它）
- ai_controller_creation_helpers
- project_plan_builder

## 它依赖的 core 模块
- json_utils
- llm_client
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_creation_helpers_input_resilience.py
- tests/test_dynamic_genre_config_validation.py
- tests/test_genre_soften_p4.py
- tests/test_historical_regression_mutex_matrix.py
