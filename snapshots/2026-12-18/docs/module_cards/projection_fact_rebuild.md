# 模块卡 · core/projection_fact_rebuild

> 源: `core/projection_fact_rebuild.py` · 147 行 · 卡生成于 mtime 1797346687
> 职责: 按章 facts 证据快照：只重算本章事实，不重放全局人物/伏笔副作用。

## 入口符号（行号定位用，禁止整读源码）
- def `_snapshot_path` L18
- def `_default_extractor` L22
- def `_verification_metadata` L32
- def `_verified_facts` L45
- def `_mark_facts_current` L82
- def `persist_verified_fact_snapshot` L95
- def `rebuild_chapter_facts_projection` L113

## 调用方（谁 import 它）
- chapter_accepted_effects
- chapter_accepted_fact_effects
- chapter_accepted_projection_effects
- memory_projection_rebuild
- projection_foreshadow_recovery
- projection_rebuilders

## 它依赖的 core 模块
- chapter_generator
- chapter_state_store
- fact_pipeline
- verified_fact_snapshot_writer

## 读取的配置键
- （无）

## 相关测试
- tests/test_accepted_fact_snapshot_projection.py
- tests/test_accepted_recovery_quality_and_memory.py
- tests/test_context_summary_chapter_identity.py
- tests/test_facts_recovery_requires_real_extractor.py
- tests/test_foreshadow_recovery_requires_extractor.py
