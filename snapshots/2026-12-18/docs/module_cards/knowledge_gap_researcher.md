# 模块卡 · core/knowledge_gap_researcher

> 源: `core/knowledge_gap_researcher.py` · 600 行 · 卡生成于 mtime 1796750906
> 职责: 知识缺口研究引擎 (V8.0)

## 入口符号（行号定位用，禁止整读源码）
- class `KnowledgeGap` L53
- class `ResearchResult` L66
- class `KnowledgePacket` L79
- class `KnowledgeGapResearcher` L94
- def `get_knowledge_gap_researcher` L555
- def `analyze_and_research` L560
- def `inject_research_knowledge` L583

## 调用方（谁 import 它）
- context_builder
- semantic_knowledge_analyzer

## 它依赖的 core 模块
- config
- log_compat
- paths
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_p1_ghost_imports.py
- tests/test_semantic_knowledge_research.py
- tests/test_writing_context_kri.py
