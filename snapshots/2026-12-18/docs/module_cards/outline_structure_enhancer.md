# 模块卡 · core/outline_structure_enhancer

> 源: `core/outline_structure_enhancer.py` · 2278 行 · 卡生成于 mtime 1796801224
> 职责: 大纲结构增强器 (Outline Structure Enhancer)

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterFunctionType` L51
- class `ChapterFunctionAssignment` L87
- class `SceneType` L132
- class `ScenePurpose` L156
- class `SceneCard` L179
- class `CausalLink` L235
- class `ConstraintPriority` L283
- class `FlexibleConstraint` L304
- class `FlexibleConstraintPacket` L360
- class `OutlineQualityReport` L465
- class `EnhancedOutline` L531
- class `OutlineStructureEnhancer` L609
- class `OutlineStructureError` L2148
- class `DataPersistenceError` L2152
- class `ValidationError` L2156
- def `_setup_stream_logger` L27
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- outline_enhancement_engine
- outline_generation_orchestration_mixin
- outline_traditional_generator_mixin

## 它依赖的 core 模块
- outline_chapter_function_sequence

## 读取的配置键
- （无）

## 相关测试
- tests/test_outline_circular_guard.py
