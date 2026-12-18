# 模块卡 · core/chapter_generation_validation_support

> 源: `core/chapter_generation_validation_support.py` · 57 行 · 卡生成于 mtime 1797147031
> 职责: 章节生成后的独立验证规则；不调用模型、不修改正文。

## 入口符号（行号定位用，禁止整读源码）
- def `rewritten_paragraph` L10
- def `critic_for_content` L24
- def `is_refusal` L40
- def `minimum_content_words` L45
- def `short_content_error` L50

## 调用方（谁 import 它）
- chapter_generation_pipeline_mixin

## 它依赖的 core 模块
- refusal_recovery

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_generation_validation_support.py
