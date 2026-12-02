# 模块卡 · core/setting_relationship_engine

> 源: `core/setting_relationship_engine.py` · 3140 行 · 卡生成于 mtime 1792332127
> 职责: 设定关联引擎模块 (Setting Relationship Engine)

## 入口符号（行号定位用，禁止整读源码）
- class `RelationshipType` L103
- class `RelationshipStrength` L121
- class `RelationshipDirection` L136
- class `SettingRelationship` L182
- class `RelationshipGraph` L253
- class `RelationshipPath` L306
- class `RelationshipImpact` L360
- class `SettingCluster` L420
- class `CentralityResult` L458
- class `RelationshipSuggestion` L487
- class `ConsistencyViolation` L530
- class `SettingRelationshipEngine` L564
- def `get_relationship_engine` L3037
- def `add_setting_relationship` L3046
- def `find_setting_path` L3082
- def `get_setting_impacts` L3096
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- quality_assurance_pipeline
- setting_card_manager

## 它依赖的 core 模块
- atomic_write
- enhanced_event_bus
- event_bus
- event_emit_mixin
- paths
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
