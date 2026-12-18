# 模块卡 · core/writing_operation_lease

> 源: `core/writing_operation_lease.py` · 359 行 · 卡生成于 mtime 1797362176
> 职责: 项目级写入门闸：进程内互斥 + 跨进程所有权记录 + 心跳/fencing。

## 入口符号（行号定位用，禁止整读源码）
- class `ProjectBusyError` L43
- class `ProjectOperationLease` L50
- class `ProjectOperationGate` L190
- def `_utcnow` L23
- def `_iso` L27
- def `_parse` L31
- def `_process_identity` L94
- def `_record_pid` L123
- def `_record_token` L130
- def `_next_fencing_token` L137
- def `_process_identity_changed` L147
- def `_windows_process_alive` L153
- def `_posix_process_alive` L167
- def `_process_alive` L179

## 调用方（谁 import 它）
- ai_controller_writing_entry_mixin
- writing_command_service

## 它依赖的 core 模块
- atomic_write

## 读取的配置键
- （无）

## 相关测试
- tests/test_book_run_control_heartbeat.py
- tests/test_writing_command_service.py
- tests/test_writing_project_operation_lease.py
