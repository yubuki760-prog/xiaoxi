# 模块卡 · core/writing_command_service

> 源: `core/writing_command_service.py` · 593 行 · 卡生成于 mtime 1797413874
> 职责: 按钮、聊天、CLI、托盘共用的写作命令应用服务。

## 入口符号（行号定位用，禁止整读源码）
- class `CommandRequest` L39
- class `CommandResult` L52
- class `CommandDescriptor` L68
- class `CommandDeniedError` L78
- class `WritingCommandService` L86
- def `_now` L34

## 调用方（谁 import 它）
- ai_controller_writing_entry_mixin
- gui_writing_center
- writing_cli
- writing_cli_commands_mixin

## 它依赖的 core 模块
- writing_command_results
- writing_diagnostic
- writing_operation_lease
- writing_plan_migration_service
- writing_project_service

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_accessibility.py
- tests/test_writing_center_project_actions.py
- tests/test_writing_cli.py
- tests/test_writing_command_audit_result_summary.py
- tests/test_writing_command_service.py
