# 模块卡 · core/authoritative_path_engine

> 源: `core/authoritative_path_engine.py` · 590 行 · 卡生成于 mtime 1797253951
> 职责: 【引擎1：权威路径引擎（AuthoritativePathEngine）】

## 入口符号（行号定位用，禁止整读源码）
- class `AuthoritativePathEngine` L523
- def `_emit` L92
- def `_norm` L106
- def `classify_project_id` L112
- def `sanitize_project_id` L136
- def `validated_project_dir` L205
- def `_load_plan` L287
- def `resolve_project_dir` L302
- def `_ap_hint_dir` L373
- def `_ap_plan_dir` L383
- def `_ap_pid_candidates` L394
- def `_ap_scan_project_root` L403
- def `_ap_sanitized_dirs` L433
- def `resolve_outline_paths` L454

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- ai_controller_helpers
- ai_controller_patch
- ai_controller_project_state_mixin
- ai_controller_recovery_support
- ai_controller_routing_helpers
- ai_controller_runtime_mixin
- health_check
- outline_application_service
- outline_generation_flow_support
- …共 22 个

## 它依赖的 core 模块
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_authoritative_project_alias.py
- tests/test_import_cycles.py
- tests/test_legacy_authoritative_pid_scan.py
