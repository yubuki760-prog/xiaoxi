# 模块卡 · core/writing_entry_ipc

> 源: `core/writing_entry_ipc.py` · 161 行 · 卡生成于 mtime 1796704853
> 职责: 托盘/外部进程打开写作中心的轻量 IPC。

## 入口符号（行号定位用，禁止整读源码）
- class `_FcntlLock` L25
- def `request_path` L47
- def `request_writing_center` L52
- def `read_valid_request` L73
- def `_thread_lock_for` L91
- def `_claim_file_lock` L102
- def `consume_writing_center_request` L137

## 调用方（谁 import 它）
- gui
- writing_entry_feature

## 它依赖的 core 模块
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_writing_disabled_legacy_chat.py
- tests/test_writing_entry_ipc.py
- tests/test_writing_gui_smoke.py
