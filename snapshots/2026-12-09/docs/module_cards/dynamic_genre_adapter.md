# 模块卡 · core/dynamic_genre_adapter

> 源: `core/dynamic_genre_adapter.py` · 492 行 · 卡生成于 mtime 1796305680
> 职责: 动态题材适配器 - 筱溪写作系统 1.39.01

## 入口符号（行号定位用，禁止整读源码）
- class `DynamicGenreAdapter` L163
- def `_get_cache_path` L66
- def `_load_cached_config` L73
- def `_save_cached_config` L91
- def `get_dynamic_genre_adapter` L466
- def `get_genre_config` L475
- def `get_quality_weights` L480
- def `get_forbidden_words` L485
- def `get_writing_tips` L490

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
- tests/test_genre_soften_p4.py
- tests/test_historical_regression_mutex_matrix.py
