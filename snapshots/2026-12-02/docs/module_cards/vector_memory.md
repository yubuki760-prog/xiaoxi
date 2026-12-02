# 模块卡 · core/vector_memory

> 源: `core/vector_memory.py` · 791 行 · 卡生成于 mtime 1792324429
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `VectorMemory` L39

## 调用方（谁 import 它）
- ai_controller
- chapter_generator
- context_builder
- outline_detail_filler

## 它依赖的 core 模块
- atomic_write
- chinese_semantic_tokenizer
- config
- llm_utils
- log_compat
- memory_health
- safe_utils

## 读取的配置键
- `VECTOR_MEMORY_LLM_RERANK_ENABLED`

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_memory_chain_repair.py
