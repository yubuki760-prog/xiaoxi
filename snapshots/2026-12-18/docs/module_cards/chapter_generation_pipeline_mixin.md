# 模块卡 · core/chapter_generation_pipeline_mixin

> 源: `core/chapter_generation_pipeline_mixin.py` · 1710 行 · 卡生成于 mtime 1797432447
> 职责: ChapterGenerator 的 GHC 约束提示、事实提交与段落修订 Mixin。

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterGenerationPipelineMixin` L70
- def `_continuity_soft_block` L54
- def `_anchor_add_name` L60

## 调用方（谁 import 它）
- chapter_generator

## 它依赖的 core 模块
- chapter_generation_validation_support
- chapter_generator_asset_helpers
- chapter_generator_relationship_helpers
- chapter_length_audit
- chapter_prose_view
- chapter_save_copy
- character_relationship_graph
- config
- deep_lore_expander
- demand_semantic_contract

## 读取的配置键
- （无）

## 相关测试
- tests/test_accepted_fact_snapshot_projection.py
- tests/test_arc_quality_gate_regressions.py
- tests/test_authoring_meta_runtime_guards.py
- tests/test_chapter_length_wiring.py
- tests/test_generation_production_note_cleaning.py
