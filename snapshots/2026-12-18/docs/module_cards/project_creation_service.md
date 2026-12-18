# 模块卡 · core/project_creation_service

> 源: `core/project_creation_service.py` · 1822 行 · 卡生成于 mtime 1796921971
> 职责: 项目创建与规格确认应用服务（Task11）。

## 入口符号（行号定位用，禁止整读源码）
- class `DialogueState` L54
- class `CreationPorts` L97
- class `CreationApplicationService` L122
- def `spec_payload_flags` L1637
- def `_handle_project_creation_spec_payload` L1650
- def `_handle_project_creation_status_reset` L1654
- def `merge_user_decisions_into_spec` L1657
- def `_merge_one_user_decision` L1672
- def `_merge_user_veto` L1691
- def `_merge_user_decisions_into_spec` L1703
- def `_extract_setting_veto` L1708
- def `_valid_veto_phrase` L1722
- def `_spec_recover_find_active_task` L1729
- def `_spec_recover_activate_task` L1733
- def `_spec_recover_disk_fallback` L1737
- def `_spec_recover_reapply_pending` L1741
- def `_fes_match_patterns` L1744
- def `_fes_pronoun` L1768
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_creation_compat_mixin
- ai_controller_writing_entry_mixin

## 它依赖的 core 模块
- ai_controller_creation_helpers
- ai_controller_outline_helpers
- authoritative_path_engine
- chat_application_service
- config
- deep_lore_expander
- degradation_contract
- demand_semantic_contract
- enhanced_event_bus
- fallback_trace

## 读取的配置键
- `AUTO_OUTLINE_AFTER_CREATION`
- `CHARACTER_FILE`
- `ENABLE_DEEP_LORE_GENERATION`
- `STATE_DIR`
- `VOLUME_ONLY_OUTLINE`
- `WORLD_FILE`

## 相关测试
- tests/test_architecture_contract.py
- tests/test_authoritative_project_alias.py
- tests/test_bugfix_3contracts.py
- tests/test_narrative_intent_fidelity.py
- tests/test_plan_spec_projection_recovery.py
