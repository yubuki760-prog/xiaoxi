# 模块卡 · core/fact_pipeline

> 源: `core/fact_pipeline.py` · 357 行 · 卡生成于 mtime 1796291476
> 职责: 通用事实管道（P4-1）。

## 入口符号（行号定位用，禁止整读源码）
- def `_text` L40
- def `_to_int` L45
- def `_first` L53
- def `normalize_claim` L62
- def `normalize_claims` L87
- def `claim_hash` L105
- def `_t1_reason` L112
- def `t1_filter` L125
- def `_group_by_kind` L138
- def `_prompt_head` L146
- def `_claim_line` L156
- def `build_batch_verify_prompt` L166
- def `verify_claims` L189
- def `plan_pipeline` L203
- def `run_pipeline` L219
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- prompt_planner

## 它依赖的 core 模块
- character_timeline_entries

## 读取的配置键
- （无）

## 相关测试
- tests/test_fact_pipeline.py
- tests/test_pipeline_migration.py
- tests/test_unified_fact_pipeline.py
