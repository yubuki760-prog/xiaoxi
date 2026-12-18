# 模块卡 · core/research_knowledge_bridge

> 源: `core/research_knowledge_bridge.py` · 630 行 · 卡生成于 mtime 1797003460
> 职责: 知识研究桥接器 (V8.0)

## 入口符号（行号定位用，禁止整读源码）
- class `ResearchKnowledgeStore` L46
- class `KnowledgeFormatter` L264
- class `ResearchKnowledgeBridge` L526
- def `get_research_bridge` L599
- def `persist_research_knowledge` L604
- def `get_research_knowledge` L613
- def `get_director_knowledge` L618
- def `get_scoring_knowledge` L623
- def `get_inspection_knowledge` L628

## 调用方（谁 import 它）
- context_builder
- highlight_director
- quality_inspector
- quality_scoring_rules

## 它依赖的 core 模块
- paths
- plan_manifest
- safe_exceptions
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_highlight_directive_wiring.py
- tests/test_legacy_research_project_isolation.py
