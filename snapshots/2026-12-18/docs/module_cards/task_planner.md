# 模块卡 · core/task_planner

> 源: `core/task_planner.py` · 984 行 · 卡生成于 mtime 1797415021
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `TaskPlanner` L81
- def `_identity_conflict` L29
- def `_align_identity_fields` L42
- def `reconcile_identity_projection` L56

## 调用方（谁 import 它）
- ai_controller
- setting_identity_assets

## 它依赖的 core 模块
- authoritative_path_engine
- config
- json_utils
- llm_utils
- log_compat
- plan_manifest
- project_state_manager
- safe_exceptions
- safe_utils
- spec_schema

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_controller_helper_extraction.py
- tests/test_architecture_characterization.py
- tests/test_author_directive_routing.py
- tests/test_batch_writing_authorization_entry.py
- tests/test_book_final_audit.py
