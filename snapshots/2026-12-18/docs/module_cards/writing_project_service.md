# 模块卡 · core/writing_project_service

> 源: `core/writing_project_service.py` · 806 行 · 卡生成于 mtime 1797530229
> 职责: 写作中心项目应用服务：扫描分类、最近项目、路径修复与受控资源解析。

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectDescriptor` L111
- class `WritingProjectService` L144
- def `_now` L47
- def `_read_json` L51
- def `_preserve_invalid_workspace` L61
- def `_sha256` L70
- def `_safe_nonnegative_int` L78
- def `_document_text` L85
- def `_document_project_id` L91
- def `_infer_project_id` L98

## 调用方（谁 import 它）
- ai_controller_writing_entry_mixin
- gui_writing_center_actions
- gui_writing_center_resources
- writing_cli
- writing_command_service

## 它依赖的 core 模块
- atomic_write
- paths
- writing_plan_migration_service
- writing_project_paths
- writing_project_repair
- writing_workspace_fields

## 读取的配置键
- （无）

## 相关测试
- tests/test_extended_import_cycles.py
- tests/test_plan_revision_resilience.py
- tests/test_writing_plan_migration_workspace.py
- tests/test_writing_project_repair_path_bounds.py
- tests/test_writing_project_service.py
