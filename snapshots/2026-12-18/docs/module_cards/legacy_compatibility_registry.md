# 模块卡 · core/legacy_compatibility_registry

> 源: `core/legacy_compatibility_registry.py` · 312 行 · 卡生成于 mtime 1797355579
> 职责: 旧版兼容状态注册表 V2 —— 候选分类、状态管理、持久化与统计报告。

## 入口符号（行号定位用，禁止整读源码）
- class `LegacyCompatibilityEntry` L39
- class `LegacyCompatibilityRegistry` L94

## 调用方（谁 import 它）
- legacy_compatibility_upgrader

## 它依赖的 core 模块
- safe_io

## 读取的配置键
- （无）

## 相关测试
- tests/test_full_feature_implementation_matrix.py
- tests/test_legacy_compatibility_upgrade_safety.py
- tests/test_legacy_registry_input_types.py
