# 模块卡 · core/narrative_coherence_engine

> 源: `core/narrative_coherence_engine.py` · 2443 行 · 卡生成于 mtime 1796374649
> 职责: 叙事连贯性引擎 - 版本 1.37.00

## 入口符号（行号定位用，禁止整读源码）
- class `CoherenceDimension` L54
- class `SeverityLevel` L66
- class `PlotHoleType` L73
- class `CoherenceCheckResult` L89
- class `ForeshadowingEntry` L120
- class `CharacterState` L144
- class `ChapterFingerprint` L167
- class `CoherenceRules` L219
- class `TextExtractor` L327
- class `NarrativeCoherenceEngine` L1280
- def `_nce_detect_forgotten_characters` L563
- def `_nce_detect_forgotten_plotlines` L593
- def `_nce_build_event_keyword_map` L615
- def `_nce_detect_contradictory_events` L629
- def `_nce_check_event_pair_contradiction` L645
- def `_nce_detect_timeline_gap` L673
- def `_nce_detect_knowledge_leak` L704
- def `_nce_fp_normalize_characters` L739
- def `_nce_fp_build_character_states` L767
- def `_nce_fp_apply_locations` L789
- def `_nce_fp_apply_relationships` L797
- def `_nce_fp_apply_possessions` L805
- def `_nce_fp_build_world_state` L811
- def `_nce_fp_build_foreshadowing_entries` L828
- def `_nce_fp_find_resolved_foreshadowing` L846
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- book_final_audit
- coherence_audit_scheduler
- v37_ultimate_enhancer

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_coherence_audit_fingerprint_wiring.py
- tests/test_long_form_audit_layers.py
