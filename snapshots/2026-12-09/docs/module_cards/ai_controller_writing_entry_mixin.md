# 模块卡 · core/ai_controller_writing_entry_mixin

> 源: `core/ai_controller_writing_entry_mixin.py` · 519 行 · 卡生成于 mtime 1796628147
> 职责: AIController 写作中心薄适配：项目上下文、统一命令与 BookRun 控制。

## 入口符号（行号定位用，禁止整读源码）
- class `AIWritingEntryMixin` L12

## 调用方（谁 import 它）
- ai_controller_project_state_mixin

## 它依赖的 core 模块
- book_export_service
- book_run
- book_run_adapter
- chapter_persistence_subscriber
- paths
- project_creation_service
- project_reuse_manager
- unified_state_sync
- writing_command_service
- writing_operation_lease

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_controller_adapter.py
- tests/test_writing_launch_entry.py
- tests/test_writing_project_closeout.py
- core/tests/test_wiring.py
