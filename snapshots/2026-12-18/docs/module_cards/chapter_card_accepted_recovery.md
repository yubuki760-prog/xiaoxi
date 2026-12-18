# 模块卡 · core/chapter_card_accepted_recovery

> 源: `core/chapter_card_accepted_recovery.py` · 167 行 · 卡生成于 mtime 1797242392
> 职责: accepted 章节卡的语义补偿：同 hash 摘要 + facts 快照，不调用模型、不改正文。

## 入口符号（行号定位用，禁止整读源码）
- def `accepted_summary` L13
- def `fact_snapshot` L28
- def `_existing_character_names` L43
- def `_plan_character_names` L57
- def `_authoritative_character_names` L71
- def `_preserved_semantics` L81
- def `_block_existing_semantics` L96
- def `rebuild_accepted_card` L112

## 调用方（谁 import 它）
- chapter_card_vector_rebuild

## 它依赖的 core 模块
- chapter_card_manager
- chapter_card_projection_support
- chapter_card_semantic_projection

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
