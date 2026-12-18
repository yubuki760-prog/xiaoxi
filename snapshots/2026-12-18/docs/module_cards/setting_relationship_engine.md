# 模块卡 · core/setting_relationship_engine

> 源: `core/setting_relationship_engine.py` · 3085 行 · 卡生成于 mtime 1796664304
> 职责: 设定关联引擎模块 (Setting Relationship Engine)

## 入口符号（行号定位用，禁止整读源码）
- class `RelationshipType` L103
- class `RelationshipStrength` L121
- class `RelationshipDirection` L136
- class `SettingRelationship` L187
- class `RelationshipGraph` L258
- class `RelationshipPath` L311
- class `RelationshipImpact` L365
- class `SettingCluster` L425
- class `CentralityResult` L463
- class `RelationshipSuggestion` L492
- class `ConsistencyViolation` L535
- class `SettingRelationshipEngine` L569
- def `get_relationship_engine` L2982
- def `add_setting_relationship` L2991
- def `find_setting_path` L3027
- def `get_setting_impacts` L3041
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
- tests/test_c1_atomic_write_sites_b2bii.py
