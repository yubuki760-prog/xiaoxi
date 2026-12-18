# 模块卡 · core/setting_mutation_service

> 源: `core/setting_mutation_service.py` · 344 行 · 卡生成于 mtime 1797530229
> 职责: 用户显式设定变更的真实账本写入与回读验证。

## 入口符号（行号定位用，禁止整读源码）
- def `operation_for_demand` L76
- def `_safe_setting_target` L80
- def `_target_from_prompt` L89
- def `_target_from_candidates` L104
- def `setting_target_from_demand` L110
- def `restore_explicit_setting_targets` L118
- def `load_setting_ledger` L134
- def `_verify_after_write` L153
- def `_archive_card_files` L167
- def `_refresh_card_assets` L173
- def `_synchronize_identity` L179
- def `_first_str` L188
- def `_field_delete_marker` L193
- def `_prepare_mutation_result` L201
- def `_commit_mutation_result` L223
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_demand_actions_mixin
- ai_controller_demand_support
- user_demand_analysis_mixin

## 它依赖的 core 模块
- atomic_write
- setting_identity_assets
- setting_mutation_planning
- setting_mutation_planning_fields
- setting_plan_snapshot_sync
- user_demand_models

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_setting_propagation_safety.py
- tests/test_setting_identity_archive_persistence.py
- tests/test_setting_identity_legacy_title_archive.py
- tests/test_setting_mutation_field_delete.py
- tests/test_setting_mutation_persistence.py
