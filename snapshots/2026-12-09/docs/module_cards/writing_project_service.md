# 模块卡 · core/writing_project_service

> 源: `core/writing_project_service.py` · 804 行 · 卡生成于 mtime 1796627104
> 职责: 写作中心项目应用服务：扫描分类、最近项目、路径修复与受控资源解析。

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectPathError` L34
- class `RepairCandidate` L107
- class `ProjectDescriptor` L114
- class `WritingProjectService` L258
- def `_now` L38
- def `_read_json` L42
- def `_sha256` L52
- def `_is_relative_to` L60
- def `_looks_like_project` L68
- def `_safe_nonnegative_int` L81
- def `_document_text` L88
- def `_infer_project_id` L94
- def `_state_index_paths` L143
- def `_candidate_paths` L152
- def `_candidate_reason` L163
- def `_resolved_project_directory` L175
- def `repair_candidates` L185
- def `_resolve_existing_path` L203
- def `_ensure_within_roots` L211
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_writing_entry_mixin
- gui_writing_center_actions
- gui_writing_center_resources
- writing_cli
- writing_command_service
- writing_plan_migration

## 它依赖的 core 模块
- atomic_write
- paths
- writing_plan_migration_service

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_project_service.py
