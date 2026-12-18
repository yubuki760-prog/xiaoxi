# 模块卡 · core/book_final_audit_foreshadow

> 源: `core/book_final_audit_foreshadow.py` · 185 行 · 卡生成于 mtime 1797516644
> 职责: book_final_audit 伏笔台账审计子模块：tracker/legacy 台账读取与告警条目构造。

## 入口符号（行号定位用，禁止整读源码）
- def `_finish_without_legacy_ledger` L11
- def `_finish_legacy_ledger_error` L30
- def `_read_tracker_audit` L45
- def `_seed_is_bound` L63
- def `_partition_seeds` L74
- def `_demote_unverified_auto_seeds` L90
- def `_stale_tracker_findings` L106
- def `_overdue_tracker_findings` L117
- def `_unbound_tracker_findings` L137
- def `_append_tracker_findings` L148
- def `_read_overdue_foreshadow` L156
- def `_foreshadow_finding` L171
- def `_new_foreshadow_manager` L182

## 调用方（谁 import 它）
- book_final_audit

## 它依赖的 core 模块
- book_foreshadow_ledgers
- foreshadowing_payoff_manager
- quality_foreshadow_view

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
