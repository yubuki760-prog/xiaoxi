# 模块卡 · core/chapter_accepted_effects

> 源: `core/chapter_accepted_effects.py` · 205 行 · 卡生成于 mtime 1797530543
> 职责: accepted 章节的事件载荷、至少一次发布与 Lore 副作用。

## 入口符号（行号定位用，禁止整读源码）
- def `accepted_event_payload` L10
- def `publish_accepted_events` L41
- def `missing_accepted_chapters` L93
- def `_accepted_replay_context` L104
- def `_replay_missing_six_piece` L121
- def `_restore_verified_memory` L137
- def `compensate_accepted_chapter` L147
- def `accepted_side_effects` L179

## 调用方（谁 import 它）
- chapter_application_service
- tests.test_wiring

## 它依赖的 core 模块
- accepted_effect_keys
- chapter_accepted_fact_effects
- chapter_accepted_projection_effects
- chapter_completion_evidence
- chapter_state_store
- chapter_summary_evidence
- enhanced_event_bus
- memory_projection_rebuild
- projection_fact_rebuild
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_accepted_fact_snapshot_projection.py
- tests/test_accepted_recovery_quality_and_memory.py
- tests/test_accepted_summary_propagation.py
- tests/test_arc_accepted_identity_projection.py
- tests/test_foreshadow_accepted_source_hash.py
