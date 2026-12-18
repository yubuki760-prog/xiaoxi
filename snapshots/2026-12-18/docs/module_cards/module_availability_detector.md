# 模块卡 · core/module_availability_detector

> 源: `core/module_availability_detector.py` · 310 行 · 卡生成于 mtime 1796839292
> 职责: V18.1 模块可用性探测器 —— 集中式管理可选模块的导入与降级

## 入口符号（行号定位用，禁止整读源码）
- class `ModuleImportance` L28
- class `OptionalModule` L36
- class `ModuleAvailabilityDetector` L62
- def `_register_known_modules` L179

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- degradation_registry

## 读取的配置键
- （无）

## 相关测试
- tests/test_full_feature_implementation_matrix.py
- tests/test_legacy_module_availability_safety.py
