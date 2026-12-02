# 模块卡 · core/character_relationship_graph

> 源: `core/character_relationship_graph.py` · 2906 行 · 卡生成于 mtime 1791969362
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
- def `get_relationship_graph` L2748
- def `create_sample_graph` L2762

## 调用方（谁 import 它）
- ai_controller
- context_builder
- quality_inspector

## 它依赖的 core 模块
- event_bus
- paths
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- test_50w/test_new_modules.py
