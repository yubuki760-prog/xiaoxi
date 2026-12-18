# 模块卡 · core/chapter_generator

> 源: `core/chapter_generator.py` · 1792 行 · 卡生成于 mtime 1797433112
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterGenerator` L298
- def `_continuity_soft_block` L127
- def `_bigram_set` L159
- def `_anchor_add_name` L174
- def `create_chapter_generator` L1780

## 调用方（谁 import 它）
- ai_controller
- memory_projection_rebuild
- projection_fact_rebuild
- tests.test_p2_back_stage
- tests.test_round5_regressions

## 它依赖的 core 模块
- chapter_generation_pipeline_mixin
- chapter_generation_quality_mixin
- chapter_generator_asset_helpers
- chapter_generator_context_helpers
- chapter_generator_relationship_helpers
- chapter_generator_scene_helpers
- chapter_persistence_mixin
- chapter_prompt_assembly_mixin
- chapter_prompt_context_mixin
- chapter_state_lifecycle_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac6_quality_entry_parity.py
- tests/test_ai_cliche_terms_single_source.py
- tests/test_ai_controller_arc_routing.py
- tests/test_arch_dep_graph.py
- tests/test_arc_quality_gate_regressions.py
