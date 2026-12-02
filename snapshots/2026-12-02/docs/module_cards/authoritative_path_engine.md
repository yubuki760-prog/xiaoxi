# 模块卡 · core/authoritative_path_engine

> 源: `core/authoritative_path_engine.py` · 538 行 · 卡生成于 mtime 1792243249
> 职责: 【引擎1：权威路径引擎（AuthoritativePathEngine）】

## 入口符号（行号定位用，禁止整读源码）
- class `AuthoritativePathEngine` L471
- def `_emit` L93
- def `_norm` L107
- def `classify_project_id` L113
- def `sanitize_project_id` L137
- def `validated_project_dir` L199
- def `_load_plan` L281
- def `resolve_project_dir` L296
- def `resolve_outline_paths` L402

## 调用方（谁 import 它）
- ai_controller
- ai_controller_helpers
- ai_controller_patch
- health_check
- outline_manager
- outline_readiness_gate
- path_utils
- project_reuse_manager
- project_state_manager
- state_manager
- …共 13 个

## 它依赖的 core 模块
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_import_cycles.py
