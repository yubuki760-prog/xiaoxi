# 模块卡 · core/chapter_fact_candidates

> 源: `core/chapter_fact_candidates.py` · 231 行 · 卡生成于 mtime 1797092310
> 职责: 中文章节事实候选：仅用文本时序与词面信号提示人工复核，不自动改稿。

## 入口符号（行号定位用，禁止整读源码）
- def `_terms` L41
- def `_term_spans` L46
- def `_sentence` L58
- def `_gap` L65
- def `_negated` L73
- def `_has_cost` L77
- def `_temporal_acquisition` L89
- def `_acquisitions` L94
- def `_quote` L114
- def `_candidate` L125
- def `_finalize` L144
- def `_knowledge_claim_blocked` L160
- def `_knowledge_claim` L168
- def `detect_knowledge_candidates` L195
- def `detect_power_cost_candidates` L217
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- continuity_candidate_audit

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_fact_candidates.py
