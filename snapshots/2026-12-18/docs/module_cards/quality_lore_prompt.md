# 模块卡 · core/quality_lore_prompt

> 源: `core/quality_lore_prompt.py` · 108 行 · 卡生成于 mtime 1797310144
> 职责: 设定揭露质检的提示词构造；从 quality_ai_consistency_mixin 拆出，行为保持不变。

## 入口符号（行号定位用，禁止整读源码）
- def `lore_prompt_value` L8
- def `_optional_text` L18
- def `_outline_chapter` L22
- def `_current_chapter_events` L26
- def `_next_chapter_revelations` L30
- def `_reveal_boundaries` L34
- def `_lore_context` L42
- def `build_lore_prompt` L70

## 调用方（谁 import 它）
- quality_ai_consistency_mixin

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_lore_plan_context_malformed.py
- tests/test_lore_prompt_evidence_contract.py
