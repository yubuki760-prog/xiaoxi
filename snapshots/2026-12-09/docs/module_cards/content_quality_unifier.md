# 模块卡 · core/content_quality_unifier

> 源: `core/content_quality_unifier.py` · 1595 行 · 卡生成于 mtime 1796240177
> 职责: 内容质量统一入口 - 版本 1.34.00

## 入口符号（行号定位用，禁止整读源码）
- class `EnhancementResult` L207
- class `PipelineResult` L217
- class `ContentQualityUnifier` L859
- def `_cqu_names_collect` L181
- def `_cqu_step1_infer_scene_type` L259
- def `_cqu_step2_infer_target_emotion` L295
- def `_cqu_step3_extract_characters` L331
- def `_cqu_step4_character_voice` L367
- def `_cqu_outline_scene_description` L417
- def `_cqu_step5_scene_architecture` L432
- def `_cqu_outline_emotion_context` L488
- def `_cqu_step6_emotional_resonance` L502
- def `_cqu_step7_writing_technique` L558
- def `_cqu_step8_assemble` L612
- def `_cqu_step9_prompt_depth` L646
- def `_cqu_dict_texts` L720
- def `_cqu_value_texts` L730
- def `_cqu_collect_priority_texts` L747
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- v35_ultimate_enhancer

## 它依赖的 core 模块
- character_voice_system
- emotional_resonance_engine
- log_compat
- prompt_depth_engineering
- scene_architecture_engine
- writing_technique_injector

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
