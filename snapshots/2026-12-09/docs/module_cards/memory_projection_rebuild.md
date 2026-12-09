# 模块卡 · core/memory_projection_rebuild

> 源: `core/memory_projection_rebuild.py` · 379 行 · 卡生成于 mtime 1796722750
> 职责: 从当前 accepted 正文重建章节记忆投影。

## 入口符号（行号定位用，禁止整读源码）
- def `_now` L24
- def `_read` L28
- def `_write` L36
- def `_text` L43
- def `_evidence_ok` L47
- def `_add_name` L52
- def `_known_character_names` L61
- def `_mentioned` L75
- def `_character_entry` L79
- def `_normalise_characters` L93
- def `_normalise_events` L108
- def `_normalise_foreshadows` L129
- def `_default_extractor` L150
- def `rebuild_project_memory` L166
- def `_store_summary` L192
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- chapter_generator
- chapter_state_store
- quality_context_assembler
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_memory_projection_rebuild.py
