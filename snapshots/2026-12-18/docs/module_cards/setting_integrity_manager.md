# 模块卡 · core/setting_integrity_manager

> 源: `core/setting_integrity_manager.py` · 999 行 · 卡生成于 mtime 1797495830
> 职责: 设定完整性管理器 — 解决写作管道中设定被截断/丢失/脑补的问题。

## 入口符号（行号定位用，禁止整读源码）
- class `SettingIntegrityManager` L45

## 调用方（谁 import 它）
- outline_constraint_mixin
- setting_card_manager

## 它依赖的 core 模块
- log_compat
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_protagonist_name_cascade.py
- tests/test_setting_integrity_input_resilience.py
