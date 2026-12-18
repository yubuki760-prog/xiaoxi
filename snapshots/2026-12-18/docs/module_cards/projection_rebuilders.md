# 模块卡 · core/projection_rebuilders

> 源: `core/projection_rebuilders.py` · 204 行 · 卡生成于 mtime 1797257521
> 职责: N4c 派生投影重建回执：只在真实产物写入且内容核对成功后标 current。

## 入口符号（行号定位用，禁止整读源码）
- def `rebuild_available_projections` L25
- def `rebuild_summary_projection_from_artifact` L33
- def `regenerate_accepted_summary` L38
- def `_recovery_needed` L45
- def `_recover_one` L55
- def `recover_pending_facts` L67
- def `recover_pending_foreshadow` L84
- def `_summary_recovery_item` L93
- def `_recover_artifact_projections` L107
- def `_shared_semantic_extractor` L132
- def `_recover_semantic_projections` L151
- def `recover_pending_projections` L171

## 调用方（谁 import 它）
- book_run_adapter
- chapter_accepted_projection_effects
- chapter_generation_commit
- prose_reading_app

## 它依赖的 core 模块
- chapter_card_projection_support
- chapter_card_vector_rebuild
- chapter_state_store
- chapter_summary_artifact_recovery
- memory_projection_rebuild
- projection_fact_rebuild
- projection_foreshadow_recovery
- summary_projection_recovery

## 读取的配置键
- （无）

## 相关测试
- tests/test_arc_accepted_identity_projection.py
- tests/test_facts_recovery_requires_real_extractor.py
- tests/test_foreshadow_recovery_requires_extractor.py
- tests/test_legacy_projection_card_shapes.py
- tests/test_projection_rebuilders.py
