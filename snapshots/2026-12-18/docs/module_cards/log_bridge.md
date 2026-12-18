# 模块卡 · core/log_bridge

> 源: `core/log_bridge.py` · 271 行 · 卡生成于 mtime 1797092967
> 职责: 统一日志桥接 V2 —— 回调与标准 logging 无缝共存、多输出路由与拦截器。

## 入口符号（行号定位用，禁止整读源码）
- class `LogInterceptor` L114
- class `LogBridge` L159
- def `configure_project_logging` L45
- def `get_logger` L71
- def `make_log_callback` L80
- def `create_default_callback` L104

## 调用方（谁 import 它）
- __init__
- logger
- setting_protection_guard
- setting_version_tracker

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0202_e0203_guards.py
- tests/test_log_bridge_buffer.py
