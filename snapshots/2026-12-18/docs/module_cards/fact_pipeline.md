# 模块卡 · core/fact_pipeline

> 源: `core/fact_pipeline.py` · 448 行 · 卡生成于 mtime 1797404387
> 职责: 通用事实管道（P4-1）。

## 入口符号（行号定位用，禁止整读源码）
- def `_text` L39
- def `_to_int` L44
- def `_first` L52
- def `normalize_claim` L61
- def `normalize_claims` L86
- def `claim_hash` L104
- def `_t1_reason` L111
- def `t1_filter` L127
- def `_group_by_kind` L140
- def `_prompt_head` L148
- def `_claim_line` L159
- def `build_batch_verify_prompt` L169
- def `verify_claims` L193
- def `plan_pipeline` L224
- def `run_pipeline` L245
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_generation_pipeline_mixin
- projection_fact_rebuild
- prompt_planner

## 它依赖的 core 模块
- character_timeline_entries
- quality_quote_evidence

## 读取的配置键
- （无）

## 相关测试
- tests/test_fact_pipeline.py
- tests/test_legacy_fact_pipeline_indexes.py
- tests/test_pipeline_migration.py
- tests/test_unified_fact_pipeline.py
