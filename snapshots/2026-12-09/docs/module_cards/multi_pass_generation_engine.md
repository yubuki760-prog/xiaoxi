# 模块卡 · core/multi_pass_generation_engine

> 源: `core/multi_pass_generation_engine.py` · 321 行 · 卡生成于 mtime 1796309566
> 职责: 分层多遍修订引擎（批A 实化 · 2026-12-03）：初稿 → 结构修 → 文笔修 → 连续性修。

## 入口符号（行号定位用，禁止整读源码）
- class `MultiPassConfig` L73
- class `_DefaultGoalChecker` L84
- class `_FeedbackReviser` L132
- class `MultiPassGenerationEngine` L165
- def `repetition_ratio` L35
- def `_extract_content` L43
- def `_write_content` L61
- def `create_multi_pass_engine` L317

## 调用方（谁 import 它）
- ultimate_writing_enhancer
- writing_collaboration_layer

## 它依赖的 core 模块
- log_compat

## 读取的配置键
- （无）

## 相关测试
- tests/test_multi_pass_revision.py
