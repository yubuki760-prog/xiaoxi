# 模块卡 · core/setting_identity_assets

> 源: `core/setting_identity_assets.py` · 208 行 · 卡生成于 mtime 1797508436
> 职责: 设定卡片归档、索引刷新与唯一主角身份同步。

## 入口符号（行号定位用，禁止整读源码）
- def `_card_display_name` L16
- def `_first_str` L21
- def `_card_dual_type` L29
- def `_same_card_identity` L36
- def `archive_card_files` L54
- def `refresh_card_assets` L77
- def `_rename_plan_identity` L109
- def `synchronize_task_plans` L125
- def `synchronize_identity` L148
- def `invalid_ledger_entry` L161
- def `normalize_card_ids` L174
- def `synchronize_relationship_graph` L194

## 调用方（谁 import 它）
- setting_mutation_service

## 它依赖的 core 模块
- atomic_write
- character_relationship_graph
- setting_card_manager
- task_planner

## 读取的配置键
- （无）

## 相关测试
- tests/test_f11_setting_feedback.py
- tests/test_legacy_setting_propagation_safety.py
- tests/test_setting_identity_legacy_title_archive.py
