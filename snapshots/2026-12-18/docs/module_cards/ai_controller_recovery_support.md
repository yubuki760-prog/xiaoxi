# 模块卡 · core/ai_controller_recovery_support

> 源: `core/ai_controller_recovery_support.py` · 213 行 · 卡生成于 mtime 1797158990
> 职责: AIController 大纲就绪、恢复、生成与确认的无状态辅助函数。

## 入口符号（行号定位用，禁止整读源码）
- def `_resolve_task_plan_path` L11
- def `iter_task_plan_paths` L21
- def `_active_task_entry` L62
- def `_load_task_plan_dict` L73
- def `_assign_recovered_project_id` L88
- def `_recover_task_from_outline_try_file` L104
- def `iter_outline_recovery_dirs` L122
- def `_find_project_root_from_outline_dir` L131
- def `_recover_task_from_outline_plan_hit` L146
- def `_persist_recovered_task_status` L176
- def `_recover_task_from_outline_unwrap_ppm` L190
- def `_recover_task_from_outline_bind_project_id` L197

## 调用方（谁 import 它）
- ai_controller
- ai_controller_outline_actions_mixin

## 它依赖的 core 模块
- authoritative_path_engine
- recovered_task_status_persistence
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_run_word_finalize_unified.py
- tests/test_recovery_book_run_status_persistence.py
- tests/test_recovery_control_application_service.py
- tests/test_recovery_plan_selector.py
