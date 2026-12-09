# 模块卡 · core/writing_constants

> 源: `core/writing_constants.py` · 2325 行 · 卡生成于 mtime 1796370615
> 职责: 写作共享常量集中管理 - 筱溪写作系统 1.39.01

## 入口符号（行号定位用，禁止整读源码）
- def `resolve_pronoun` L191
- def `_get_genre_config_path` L266
- def `get_genre_config` L279
- def `get_genre_keywords` L300
- def `get_genre_forbidden_words` L306
- def `get_genre_techniques` L312
- def `get_genre_style_params` L480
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
- ai_controller_creation_helpers
- chapter_generation_pipeline_mixin
- chapter_generation_quality_mixin
- chapter_prompt_assembly_mixin
- context_builder
- context_knowledge_injection_mixin
- context_text_processing_mixin
- plan_numeric_policy
- plot_progression_engine
- …共 16 个

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_cliche_terms_single_source.py
- tests/test_demand_fidelity_gen_prompt.py
- tests/test_genre_soften_p2.py
