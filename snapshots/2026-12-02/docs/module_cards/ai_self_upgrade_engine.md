# 模块卡 · core/ai_self_upgrade_engine

> 源: `core/ai_self_upgrade_engine.py` · 2756 行 · 卡生成于 mtime 1792234781
> 职责: AI 自诊断升级引擎。

## 入口符号（行号定位用，禁止整读源码）
- class `UpgradeContext` L55
- class `AISelfUpgradeEngine` L270
- def `_invoke_optional_factory` L23
- def `_run_register_start_decision` L77
- def `_run_fill_upgrade_experience` L98
- def `_run_collect_search_terms` L106
- def `_run_fill_historical_patterns` L123
- def `_run_load_upgrade_memory` L138
- def `_run_static_analysis_report` L152
- def `_run_load_previous_strategy` L169
- def `_run_apply_patches_direct` L187
- def `_run_apply_plan_patches` L202
- def `_run_apply_tangible_patch` L243
- def `_run_summary` L259

## 调用方（谁 import 它）
- engine_initializer
- self_engine_upgrade_session

## 它依赖的 core 模块
- adaptive_configuration_system
- code_analyzer
- config
- cross_domain_learning_bridge
- dynamic_core_protection
- engine_initializer
- enhanced_event_bus
- enhanced_self_healing
- evolution_coordinator
- evolution_sandbox

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_self_upgrade_phantom_getters.py
- tests/test_doubao_audit_log_phantom.py
- tests/test_doubao_engine_initializer_phantom.py
- tests/test_doubao_git_snapshot_log_callback.py
- tests/test_doubao_stock_anomaly_history_phantom.py
