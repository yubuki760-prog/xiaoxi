# 模块卡 · core/version_registry

> 源: `core/version_registry.py` · 890 行 · 卡生成于 mtime 1796106431
> 职责: 版本注册中心 - 版本 1.39.01

## 入口符号（行号定位用，禁止整读源码）
- class `VersionLayer` L55
- class `ModuleVersionInfo` L91
- class `ChangelogEntry` L191
- class `VersionRegistry` L503
- def `_normalize_layer` L70
- def `_populate_layer_aliases` L268
- def `authoritative_governance_seeds` L302
- def `authoritative_engine_seeds` L392
- def `get_version_registry` L855
- def `get_system_version` L863
- def `get_module_version` L868
- def `check_compatibility` L873
- def `generate_version_report` L878
- def `generate_update_notice` L883
- def `get_changelog` L888
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- __init__
- config_governance_engine
- self_healing
- version_sync

## 它依赖的 core 模块
- schema_guard

## 读取的配置键
- `NAME`

## 相关测试
- tests/test_opening_version_registry.py
- tests/test_version_autofix_return.py
- test_50w/test_45_governance_engines.py
