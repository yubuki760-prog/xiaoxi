# 模块卡 · core/chapter_interrupted_state_recovery

> 源: `core/chapter_interrupted_state_recovery.py` · 116 行 · 卡生成于 mtime 1797398262
> 职责: 章节候选来源与 accepted 质量的中断恢复编排。

## 入口符号（行号定位用，禁止整读源码）
- def `recover_candidate_source` L17
- def `_stale_lease` L38
- def `_apply_rejected_report` L45
- def `_rejected_candidate_eligible` L65
- def `_recover_rejected_candidate` L73
- def `recover_interrupted_state` L89

## 调用方（谁 import 它）
- chapter_state_store

## 它依赖的 core 模块
- chapter_quality_reopen_guard
- chapter_rejected_report_evidence
- safe_io

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
