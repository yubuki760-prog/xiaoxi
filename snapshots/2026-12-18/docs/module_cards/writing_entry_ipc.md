# 模块卡 · core/writing_entry_ipc

> 源: `core/writing_entry_ipc.py` · 145 行 · 卡生成于 mtime 1797499979
> 职责: 托盘/外部进程打开写作中心的轻量 IPC。

## 入口符号（行号定位用，禁止整读源码）
- def `request_path` L36
- def `request_writing_center` L41
- def `_valid_request_time` L62
- def `read_valid_request` L74
- def `_thread_lock_for` L88
- def `consume_writing_center_request` L98
- def `_is_recent_request_id` L132
- def `_record_request_id` L137

## 调用方（谁 import 它）
- gui
- writing_entry_feature

## 它依赖的 core 模块
- paths
- writing_ipc_file_lock

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_disabled_legacy_chat.py
- tests/test_writing_entry_ipc.py
- tests/test_writing_gui_smoke.py
- tests/test_writing_ipc_time_window.py
