# 模块卡 · core/topic_manager

> 源: `core/topic_manager.py` · 441 行 · 卡生成于 mtime 1797312658
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `TopicManager` L57

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- topic_manager_sqlite

## 它依赖的 core 模块
- config
- log_compat
- paths
- safe_exceptions
- topic_history_migration
- topic_json_backend
- unified_message_store

## 读取的配置键
- （无）

## 相关测试
- tests/test_import_cycles.py
- tests/test_startup_assembly_contract.py
- tests/test_topic_manager_resilience.py
- tests/test_topic_storage_header_guard.py
- tests/test_writing_gui_smoke.py
