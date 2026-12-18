# 模块卡 · core/story_structure_context

> 源: `core/story_structure_context.py` · 261 行 · 卡生成于 mtime 1796805706
> 职责: G1：把已有大纲结构件变成正文可消费的具体场景上下文。

## 入口符号（行号定位用，禁止整读源码）
- def `_text` L24
- def `_card_purpose` L30
- def `_purpose_status` L37
- def `structure_card_status` L47
- def `_chapter_number` L55
- def `_causal_for_chapter` L62
- def `_scene_cards` L72
- def `_structure_status` L81
- def `_receipt_ids` L89
- def `_structure_receipt` L99
- def `merge_enhanced_structure` L108
- def `load_enhanced_outline` L129
- def `_render_item` L144
- def `_render_scene_card` L162
- def `_causal_line` L173
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- arc_outline_context
- chapter_prompt_assembly_mixin
- outline_repository_mixin

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_story_genre_migration.py
- tests/test_story_structure_context.py
