# 模块卡 · core/chapter_persistence_subscriber

> 源: `core/chapter_persistence_subscriber.py` · 918 行 · 卡生成于 mtime 1796720771
> 职责: 章节落盘订阅方（核心：单章六件套批量事务落盘 + 发布/笔记接线层）。

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterPersistenceSubscriber` L361
- def `generate_recap` L55
- def `build_chapter_json` L144
- def `build_annotation_notes_md` L179
- def `_require_int` L230
- def `_atomic_write` L239
- def `_load_score_records` L247
- def `_update_score_records` L261
- def `_rebuild_overview` L285
- def `_load_hierarchical_volume_summaries` L304
- def `_refresh_volume_summaries` L326
- def `replay_dirty_compensations` L874
- def `register` L881
- def `deactivate_project` L911

## 调用方（谁 import 它）
- ai_controller_helpers
- ai_controller_writing_entry_mixin
- book_run_adapter
- chapter_application_service
- chapter_dirty_recovery

## 它依赖的 core 模块
- chapter_artifact_recovery
- chapter_dirty_recovery
- chapter_lifecycle
- chapter_state_store
- fallback_trace
- project_layout
- project_persistence_manager
- quality_report_rendering
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_ac4_compensation_recovery.py
- tests/test_ac4_event_replay.py
- tests/test_ac4_projection_compensation.py
- tests/test_ac4_r3_recovery.py
- tests/test_ac4_r3_review_regressions.py
