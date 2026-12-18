# 模块卡 · core/setting_change_propagator

> 源: `core/setting_change_propagator.py` · 172 行 · 卡生成于 mtime 1796831382
> 职责: 设定变更传播器（SettingChangePropagator）。

## 入口符号（行号定位用，禁止整读源码）
- class `SettingChangePropagator` L33
- def `get_setting_change_propagator` L165

## 调用方（谁 import 它）
- ai_controller_demand_actions_mixin
- ai_controller_demand_support

## 它依赖的 core 模块
- log_compat
- setting_conflict_engine

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_setting_propagation_safety.py
- tests/test_setting_mutation_field_delete.py
- tests/test_setting_mutation_real_handler.py
