# 模块卡 · core/semantic_knowledge_analyzer

> 源: `core/semantic_knowledge_analyzer.py` · 134 行 · 卡生成于 mtime 1796750756
> 职责: LLM 语义知识缺口分析，复用既有研究器取证与上下文注入。

## 入口符号（行号定位用，禁止整读源码）
- def `_log` L10
- def `_chapter_text` L19
- def `_analysis_prompt` L27
- def `_normalize_gap` L47
- def `_parse_gaps` L69
- def `_semantic_gaps` L81
- def `inject_semantic_knowledge` L107

## 调用方（谁 import 它）
- context_builder

## 它依赖的 core 模块
- config
- knowledge_gap_researcher

## 读取的配置键
- （无）

## 相关测试
- tests/test_semantic_knowledge_research.py
- tests/test_writing_context_kri.py
