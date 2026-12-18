# 模块卡 · core/character_mention_extraction

> 源: `core/character_mention_extraction.py` · 147 行 · 卡生成于 mtime 1797399866
> 职责: 角色提及的保守提取：结构化名单优先，禁止把任意中文片段当人物。

## 入口符号（行号定位用，禁止整读源码）
- def `_add_name` L29
- def `_direct_list_names` L35
- def `_dict_names` L56
- def `structured_names` L65
- def `_quoted_names` L79
- def `_title_names` L88
- def `mentioned_names` L98
- def `_summary_text` L108
- def `_outline_text` L115
- def `_context_text` L126
- def `extract_context_characters` L130

## 调用方（谁 import 它）
- vector_memory

## 它依赖的 core 模块
- character_name_normalization
- protagonist_identity_binding

## 读取的配置键
- （无）

## 相关测试
- tests/test_character_mention_extraction.py
