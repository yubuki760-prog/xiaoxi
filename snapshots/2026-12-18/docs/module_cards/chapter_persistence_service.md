# 模块卡 · core/chapter_persistence_service

> 源: `core/chapter_persistence_service.py` · 924 行 · 卡生成于 mtime 1797426843
> 职责: 章节落盘订阅方（核心：单章六件套批量事务落盘 + 发布/笔记接线层）。

## 入口符号（行号定位用，禁止整读源码）
- class `ChapterPersistenceSubscriber` L379
- def `sanitize_chapter_summary` L55
- def `authoritative_character_names` L77
- def `_recap_cast` L92
- def `_recap_overview` L99
- def `_recap_leftover` L106
- def `_recap_foreshadow` L117
- def `generate_recap` L128
- def `build_chapter_json` L180
- def `_annotation_text` L217
- def `annotations_from_quality` L222
- def `build_annotation_notes_md` L229
- def `_require_int` L242
- def `_atomic_write` L251
- def `_load_score_records` L259
- def `_update_score_records` L273
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_dirty_recovery
- chapter_persistence_subscriber
- chapter_summary_artifact_recovery

## 它依赖的 core 模块
- chapter_annotation_report
- chapter_artifact_recovery
- chapter_persistence_event_support
- chapter_quality_report_payload
- chapter_state_store
- chapter_summary_evidence
- chapter_summary_receipt_writer
- character_mention_context
- fallback_trace
- milestone_tracker

## 读取的配置键
- （无）

## 相关测试
- tests/test_cas_accepted_summary_provenance.py
- tests/test_chapter_persistence_live_path.py
- tests/test_chapter_persistence_registry_safety.py
- tests/test_chapter_receipt_import_contract.py
- tests/test_chapter_summary_evidence.py
