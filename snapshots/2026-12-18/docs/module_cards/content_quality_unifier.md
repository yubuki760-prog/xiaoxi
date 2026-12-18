# 模块卡 · core/content_quality_unifier

> 源: `core/content_quality_unifier.py` · 1599 行 · 卡生成于 mtime 1797144415
> 职责: 内容质量统一入口 - 版本 1.34.00

## 入口符号（行号定位用，禁止整读源码）
- class `EnhancementResult` L207
- class `PipelineResult` L217
- class `ContentQualityUnifier` L861
- def `_cqu_names_collect` L181
- def `_cqu_step1_infer_scene_type` L259
- def `_cqu_step2_infer_target_emotion` L295
- def `_cqu_step3_extract_characters` L331
- def `_load_project_voice` L367
- def `_project_voice_prompt` L376
- def `_voice_step_result` L383
- def `_cqu_step4_character_voice` L391
- def `_cqu_outline_scene_description` L419
- def `_cqu_step5_scene_architecture` L434
- def `_cqu_outline_emotion_context` L490
- def `_cqu_step6_emotional_resonance` L504
- def `_cqu_step7_writing_technique` L560
- def `_cqu_step8_assemble` L614
- def `_cqu_step9_prompt_depth` L648
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- v35_ultimate_enhancer

## 它依赖的 core 模块
- character_voice_fingerprint
- character_voice_system
- emotional_resonance_engine
- log_compat
- prompt_depth_engineering
- scene_architecture_engine
- writing_technique_injector

## 读取的配置键
- （无）

## 相关测试
- tests/test_content_quality_unifier_voice.py
