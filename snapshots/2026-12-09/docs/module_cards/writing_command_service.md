# 模块卡 · core/writing_command_service

> 源: `core/writing_command_service.py` · 622 行 · 卡生成于 mtime 1796627419
> 职责: 按钮、聊天、CLI、托盘共用的写作命令应用服务。

## 入口符号（行号定位用，禁止整读源码）
- class `CommandRequest` L63
- class `CommandResult` L76
- class `CommandDescriptor` L92
- class `CommandDeniedError` L102
- class `WritingCommandService` L110
- def `_now` L31
- def `_sanitize_text` L35
- def `sanitize_diagnostic` L46

## 调用方（谁 import 它）
- ai_controller_writing_entry_mixin
- gui_writing_center
- writing_cli

## 它依赖的 core 模块
- writing_diagnostic
- writing_operation_lease
- writing_plan_migration_service
- writing_project_service

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_accessibility.py
- tests/test_writing_center_widget.py
- tests/test_writing_cli.py
- tests/test_writing_command_service.py
- tests/test_writing_gui_smoke.py
