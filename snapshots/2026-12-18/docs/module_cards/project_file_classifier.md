# 模块卡 · core/project_file_classifier

> 源: `core/project_file_classifier.py` · 1369 行 · 卡生成于 mtime 1796911267
> 职责: 项目文件分类器（V7.14-1）。

## 入口符号（行号定位用，禁止整读源码）
- class `FileCategory` L57
- class `ModificationPermission` L71
- class `ClassifiedFile` L86
- class `ClassificationStats` L150
- class `ProjectFileClassifier` L318
- def `get_project_file_classifier` L1354
- def `classify_file` L1359
- def `can_modify_file` L1365

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- self_awareness_profile

## 它依赖的 core 模块
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_dynamic_core_protection_category_rules.py
- tests/test_legacy_project_classifier_isolation.py
- tests/test_p1b_ab_string_refs.py
