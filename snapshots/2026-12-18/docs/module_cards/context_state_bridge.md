# 模块卡 · core/context_state_bridge

> 源: `core/context_state_bridge.py` · 165 行 · 卡生成于 mtime 1797268400
> 职责: 上下文与章节状态之间的窄桥：摘要投影和权威结尾读取。

## 入口符号（行号定位用，禁止整读源码）
- def `robust_read_json` L15
- def `_store` L27
- def `_with_fact_snapshot` L32
- def `_enforce_summary_hash_binding` L42
- def `enrich_summaries` L59
- def `authoritative_ending_content` L94
- def `_is_strict_prior_chapter` L117
- def `_projection_warning_suffix` L131
- def `_structured_memory_summary` L148
- def `memory_summary_text` L158

## 调用方（谁 import 它）
- chapter_state_lifecycle_mixin
- context_builder
- context_character_lines_mixin
- context_knowledge_injection_mixin

## 它依赖的 core 模块
- chapter_lifecycle
- chapter_state_store

## 读取的配置键
- （无）

## 相关测试
- tests/test_context_knowledge_injection_integrity.py
- tests/test_context_state_bridge.py
- tests/test_context_summary_chapter_identity.py
- tests/test_projection_fact_rebuild.py
