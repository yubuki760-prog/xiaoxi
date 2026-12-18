# 模块卡 · core/character_relationship_graph

> 源: `core/character_relationship_graph.py` · 2828 行 · 卡生成于 mtime 1796742973
> 职责: 角色关系图谱引擎模块 (V7.15-1)

## 入口符号（行号定位用，禁止整读源码）
- class `RelationshipType` L42
- class `RelationshipDynamic` L136
- class `RelationshipDepth` L173
- class `CharacterNode` L223
- class `RelationshipEdge` L307
- class `RelationshipPath` L427
- class `RelationshipChange` L493
- class `CharacterRelationshipGraph` L565
- def `get_relationship_graph` L2670
- def `create_sample_graph` L2684

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- chapter_generation_pipeline_mixin
- context_character_lines_mixin
- quality_dimension_scoring_mixin
- setting_identity_assets

## 它依赖的 core 模块
- event_bus
- paths
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_legacy_setting_propagation_safety.py
- tests/test_relationship_direction.py
- tests/test_relationship_graph_scoping.py
- test_50w/test_new_modules.py
