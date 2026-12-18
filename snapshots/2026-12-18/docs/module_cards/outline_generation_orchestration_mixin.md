# 模块卡 · core/outline_generation_orchestration_mixin

> 源: `core/outline_generation_orchestration_mixin.py` · 589 行 · 卡生成于 mtime 1797407904
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `OutlineGenerationOrchestrationMixin` L18

## 调用方（谁 import 它）
- outline_manager

## 它依赖的 core 模块
- config
- director_enhancement_engine
- hierarchical_outline_engine
- llm_utils
- outline_enhancement_engine
- outline_enhancement_result
- outline_structure_enhancer
- progress_bar

## 读取的配置键
- `CHAPTERS_PER_VOLUME`
- `ENABLE_HIERARCHICAL_OUTLINE`
- `MAX_JSON_TOKENS`
- `OUTLINE_DIR_NAME`
- `POWER_OUTLINE_TIER`
- `VOLUME_SPLIT_THRESHOLD`

## 相关测试
- tests/test_outline_chapter_provenance.py
- tests/test_outline_plan_metadata_resilience.py
- core/tests/test_p2_middle_stage.py
