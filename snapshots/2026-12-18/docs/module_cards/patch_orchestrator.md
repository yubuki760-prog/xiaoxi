# 模块卡 · core/patch_orchestrator

> 源: `core/patch_orchestrator.py` · 560 行 · 卡生成于 mtime 1796990261
> 职责: 全流程补丁编排器。

## 入口符号（行号定位用，禁止整读源码）
- class `PatchContext` L36
- class `PatchResult` L71
- class `PatchOrchestrator` L86
- def `_utc_now` L23
- def `_safe_json` L27

## 调用方（谁 import 它）
- ai_controller
- ai_controller_capability_gap_mixin
- ai_controller_spec_extraction_mixin
- outline_manager
- project_creation_service

## 它依赖的 core 模块
- log_compat
- self_patch_gate

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_capability_routing.py
- tests/test_cross_step_compatibility_matrix.py
- tests/test_historical_regression_mutex_matrix.py
- tests/test_legacy_patch_orchestrator_identity.py
- tests/test_self_patch_gate_e2e.py
