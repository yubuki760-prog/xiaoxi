# 模块卡 · core/shutdown_manager

> 源: `core/shutdown_manager.py` · 291 行 · 卡生成于 mtime 1792396820
> 职责: 统一关闭管理引擎 (ShutdownManager)

## 入口符号（行号定位用，禁止整读源码）
- class `ShutdownPhase` L47
- class `ShutdownCallback` L69
- class `ShutdownManager` L79
- def `get_shutdown_manager` L275
- def `reset_shutdown_manager` L285

## 调用方（谁 import 它）
- gui

## 它依赖的 core 模块
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_b2c_migration_sites.py
- tests/test_gui_shutdown_log_compat.py
- tests/test_recovery_control_application_service.py
- test_50w/test_gui_restore.py
