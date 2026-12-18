# 模块卡 · core/projection_foreshadow_recovery

> 源: `core/projection_foreshadow_recovery.py` · 160 行 · 卡生成于 mtime 1797312859
> 职责: 按 accepted 正文显式重建伏笔快照并回执；不把空结果默认成“无伏笔”。

## 入口符号（行号定位用，禁止整读源码）
- def `_extracted_candidates` L11
- def `_store_verified_seeds` L18
- def `_snapshot_hooks` L62
- def `recover_foreshadow_from_facts_snapshot` L77
- def `recover_pending_foreshadow` L107
- def `_incomplete` L146

## 调用方（谁 import 它）
- chapter_accepted_projection_effects
- projection_rebuilders

## 它依赖的 core 模块
- chapter_state_store
- foreshadow_accepted_sync
- memory_projection_rebuild
- projection_fact_rebuild

## 读取的配置键
- （无）

## 相关测试
- tests/test_arc_accepted_identity_projection.py
- tests/test_foreshadow_recovery_requires_extractor.py
- tests/test_foreshadow_sync_persistence.py
