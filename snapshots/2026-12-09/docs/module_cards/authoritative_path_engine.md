# 模块卡 · core/authoritative_path_engine

> 源: `core/authoritative_path_engine.py` · 579 行 · 卡生成于 mtime 1796393345
> 职责: 【引擎1：权威路径引擎（AuthoritativePathEngine）】

## 入口符号（行号定位用，禁止整读源码）
- class `AuthoritativePathEngine` L512
- def `_emit` L93
- def `_norm` L107
- def `classify_project_id` L113
- def `sanitize_project_id` L137
- def `validated_project_dir` L199
- def `_load_plan` L281
- def `resolve_project_dir` L296
- def `_ap_hint_dir` L367
- def `_ap_plan_dir` L377
- def `_ap_pid_candidates` L388
- def `_ap_scan_project_root` L397
- def `_ap_sanitized_dirs` L422
- def `resolve_outline_paths` L443

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- ai_controller_helpers
- ai_controller_outline_support
- ai_controller_patch
- ai_controller_project_state_mixin
- ai_controller_recovery_support
- ai_controller_routing_helpers
- ai_controller_runtime_mixin
- health_check
- outline_application_service
- …共 21 个

## 它依赖的 core 模块
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_import_cycles.py
