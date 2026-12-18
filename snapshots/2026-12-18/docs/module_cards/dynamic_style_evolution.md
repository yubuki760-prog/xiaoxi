# 模块卡 · core/dynamic_style_evolution

> 源: `core/dynamic_style_evolution.py` · 2116 行 · 卡生成于 mtime 1796989865
> 职责: 动态风格进化引擎 - 版本 1.37.00

## 入口符号（行号定位用，禁止整读源码）
- class `EvolutionType` L61
- class `TrajectoryType` L70
- class `NarrativePhase` L78
- class `StoryType` L88
- class `FatigueLevel` L97
- class `StyleState` L213
- class `StyleEvolutionDirective` L260
- class `StyleTrajectoryAnalysis` L288
- class `StyleFatigueReport` L314
- class `DynamicStyleEvolution` L954
- def `_split_sentences` L836
- def `_split_paragraphs` L843
- def `_normalize_value` L850
- def `_cosine_similarity` L858
- def `_euclidean_distance` L870
- def `_style_state_to_vector` L877
- def `_detect_trend` L884
- def `_lerp` L923
- def `_get_narrative_phase_for_chapter` L930
- def `create_dynamic_style_evolution` L2089
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- v37_ultimate_enhancer

## 它依赖的 core 模块
- dynamic_style_state_codec
- text_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_dynamic_style_state_roundtrip.py
