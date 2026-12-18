# 模块卡 · core/vector_memory

> 源: `core/vector_memory.py` · 889 行 · 卡生成于 mtime 1797443893
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `VectorMemory` L62
- def `_safe_content_id` L44
- def `_chapter_num` L52

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- chapter_card_vector_rebuild
- chapter_generator
- context_builder
- outline_detail_filler

## 它依赖的 core 模块
- atomic_write
- character_mention_extraction
- chinese_semantic_tokenizer
- config
- llm_utils
- log_compat
- memory_health
- safe_utils
- vector_accepted_visibility

## 读取的配置键
- `VECTOR_MEMORY_LLM_RERANK_ENABLED`

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_chinese_tokenizer_recall.py
- tests/test_legacy_memory_health_safety.py
- tests/test_memory_chain_repair.py
- tests/test_projection_rebuilders.py
