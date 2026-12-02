# 模块卡 · core/writing_constants

> 源: `core/writing_constants.py` · 2245 行 · 卡生成于 mtime 1791969369
> 职责: 写作共享常量集中管理 - 筱溪写作系统 1.39.01

## 入口符号（行号定位用，禁止整读源码）
- def `resolve_pronoun` L184
- def `_get_genre_config_path` L259
- def `get_genre_config` L272
- def `get_genre_keywords` L293
- def `get_genre_forbidden_words` L299
- def `get_genre_techniques` L305
- def `get_genre_style_params` L471
- def `is_genre_fast_paced` L506
- def `is_genre_slow_paced` L512
- def `match_genre_by_keywords` L518
- def `add_slow_pacing_keywords` L553
- def `add_emotion_keywords` L561
- def `add_forbidden_names` L573
- def `register_gender_pronoun` L581
- def `register_style_indicator` L587
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- context_builder
- plot_progression_engine
- project_plan_builder
- quality_inspector
- setting_card_manager

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_cliche_terms_single_source.py
