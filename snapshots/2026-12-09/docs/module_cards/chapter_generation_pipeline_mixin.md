# 模块卡 · core/chapter_generation_pipeline_mixin

> 源: `core/chapter_generation_pipeline_mixin.py` · 1722 行 · 卡生成于 mtime 1796666869
> 职责: ChapterGenerator 的 GHC 约束提示、事实提交与段落修订 Mixin。

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterGenerationPipelineMixin` L71
- def `_continuity_soft_block` L55
- def `_anchor_add_name` L61

## 调用方（谁 import 它）
- chapter_generator
- projection_fact_rebuild

## 它依赖的 core 模块
- chapter_generator_asset_helpers
- chapter_generator_relationship_helpers
- character_relationship_graph
- config
- deep_lore_expander
- demand_semantic_contract
- highlight_director
- llm_utils
- lore_revelation_manager
- milestone_tracker

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_prompt_cliche_wiring.py
