# 模块卡 · core/semantic_version

> 源: `core/semantic_version.py` · 930 行 · 卡生成于 mtime 1797310907
> 职责: 筱溪语义化版本引擎 - 版本 1.38.01

## 入口符号（行号定位用，禁止整读源码）
- class `VersionComponent` L90
- class `SubsystemExtension` L121
- class `SemanticVersion` L185
- class `VersionGenerator` L664
- class `VersionRange` L742
- def `_parse_subsystems` L159
- def `convert_old_version` L830
- def `is_old_format` L860
- def `is_new_format` L868
- def `normalize_version` L883
- def `parse_version` L909
- def `create_version` L913
- def `current_system_version` L922
- def `version_to_string` L926

## 调用方（谁 import 它）
- __init__
- version_sync

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_semantic_version_contract.py
