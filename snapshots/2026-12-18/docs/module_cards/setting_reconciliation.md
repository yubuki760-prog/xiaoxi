# 模块卡 · core/setting_reconciliation

> 源: `core/setting_reconciliation.py` · 612 行 · 卡生成于 mtime 1796404297
> 职责: 设定对账与手动评估的可信裁决函数（Task 11）。

## 入口符号（行号定位用，禁止整读源码）
- class `ReconciliationResult` L45
- class `_FactRun` L187
- class `_FactOutcome` L247
- def `evaluate_outline_dependent_checks` L77
- def `load_project_ledger` L85
- def `reconcile_chapter_content` L94
- def `reconcile_setting_facts` L131
- def `_reconcile_setting_facts` L147
- def `_settings_by_name` L177
- def `_apply_fact` L195
- def `_unverified_attributes` L213
- def `_arbitration_run_status` L229
- def `_count_statuses` L239
- def `_reconcile_one_fact` L253
- def `_initial_status` L271
- def `_opposite_values` L276
- def `_arbitrate_fact` L282
- def `_has_value` L304
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_chapter_support

## 它依赖的 core 模块
- setting_ledger_manager

## 读取的配置键
- （无）

## 相关测试
- tests/test_core_fortress_snapshot.py
- tests/test_setting_reconciliation.py
- tests/test_task11_integration.py
