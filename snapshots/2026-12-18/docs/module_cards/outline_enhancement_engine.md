# 模块卡 · core/outline_enhancement_engine

> 源: `core/outline_enhancement_engine.py` · 2181 行 · 卡生成于 mtime 1796364841
> 职责: 大纲增强引擎 (Outline Enhancement Engine) - 筱溪写作系统 V17.0-UX

## 入口符号（行号定位用，禁止整读源码）
- class `GenreEnhancementProfile` L447
- class `OutlineEnhancementOrchestrator` L766
- class `OutlineLiveUpdater` L1590
- class `OutlinePromptInjector` L1645
- def `_log_suppressed` L49
- def `_normalize_genre` L415
- def `_init_genre_profiles` L477
- def `_get_genre_profile` L563
- def `_calculate_chapter_position` L584
- def `_get_position_zone` L600
- def `_determine_plot_phase` L624
- def `_determine_narrative_function` L647
- def `_determine_pacing_state` L697
- def `_get_emotional_arc` L731
- def `get_outline_enhancement_orchestrator` L2041
- def `get_outline_prompt_injector` L2053
- def `_self_test` L2072
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- outline_generation_orchestration_mixin
- outline_integrity_mixin
- outline_traditional_generator_mixin
- quality_assurance_pipeline

## 它依赖的 core 模块
- outline_structure_enhancer
- reader_feedback_loop

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_full_feature_implementation_matrix.py
