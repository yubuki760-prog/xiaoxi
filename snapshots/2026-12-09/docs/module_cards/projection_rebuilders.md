# 模块卡 · core/projection_rebuilders

> 源: `core/projection_rebuilders.py` · 220 行 · 卡生成于 mtime 1796664069
> 职责: N4c 派生投影重建回执：只在真实产物写入且内容核对成功后标 current。

## 入口符号（行号定位用，禁止整读源码）
- def `_accepted` L16
- def `_receipt` L24
- def `rebuild_chapter_card_projection` L28
- def `_read_chapter_card` L66
- def `_card_value_present` L75
- def `_card_semantic_fields` L83
- def `_pending_semantic_card` L87
- def `_chapter_card_failure` L111
- def `_chapter_card_matches` L117
- def `_card_manager` L122
- def `rebuild_vector_projection` L128
- def `_vector_memory` L162
- def `_vector_record_matches` L168
- def `rebuild_available_projections` L177
- def `recover_pending_projections` L185
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- book_run_adapter
- chapter_generation_commit
- prose_reading_app

## 它依赖的 core 模块
- chapter_card_manager
- chapter_state_store
- vector_memory

## 读取的配置键
- （无）

## 相关测试
- tests/test_projection_rebuilders.py
- tests/test_revision_projection_export_e2e.py
- tests/test_task6_review_cas.py
