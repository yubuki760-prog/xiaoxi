# 模块卡 · core/setting_conflict_engine

> 源: `core/setting_conflict_engine.py` · 1133 行 · 卡生成于 mtime 1796545137
> 职责: V17.0-UX: 结构化设定冲突检测引擎

## 入口符号（行号定位用，禁止整读源码）
- class `ConflictSeverity` L38
- class `ConflictType` L45
- class `SettingConflict` L58
- class `NumericPatternExtractor` L74
- class `LogicalMutexDetector` L155
- class `TimelineConsistencyChecker` L230
- class `SettingConflictEngine` L288
- def `get_conflict_engine` L1128

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- setting_change_propagator
- setting_constraint_enforcer

## 它依赖的 core 模块
- config
- json_utils
- log_compat
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- test_50w/test_new_modules.py
