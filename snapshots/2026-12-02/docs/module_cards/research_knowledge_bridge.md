# 模块卡 · core/research_knowledge_bridge

> 源: `core/research_knowledge_bridge.py` · 587 行 · 卡生成于 mtime 1792397113
> 职责: 知识研究桥接器 (V8.0)

## 入口符号（行号定位用，禁止整读源码）
- class `ResearchKnowledgeStore` L46
- class `KnowledgeFormatter` L241
- class `ResearchKnowledgeBridge` L483
- def `get_research_bridge` L556
- def `persist_research_knowledge` L561
- def `get_research_knowledge` L570
- def `get_director_knowledge` L575
- def `get_scoring_knowledge` L580
- def `get_inspection_knowledge` L585

## 调用方（谁 import 它）
- context_builder
- highlight_director
- quality_inspector
- quality_scoring_rules

## 它依赖的 core 模块
- paths
- safe_exceptions
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
