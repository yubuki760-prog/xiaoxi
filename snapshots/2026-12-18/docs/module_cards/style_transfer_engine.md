# 模块卡 · core/style_transfer_engine

> 源: `core/style_transfer_engine.py` · 686 行 · 卡生成于 mtime 1797311447
> 职责: 风格迁移引擎 - 筱溪写作系统 V3.2.0

## 入口符号（行号定位用，禁止整读源码）
- class `StyleFingerprint` L53
- class `StyleAnalyzer` L165
- class `StyleTransferEngine` L455
- def `_sentence_paragraph_instructions` L382
- def `_dialogue_rhetoric_instructions` L399
- def `_emotion_pov_pace_instructions` L415
- def `_punctuation_instructions` L436
- def `_style_instruction_lines` L445
- def `extract_style_from_chapters` L670
- def `generate_style_injection_prompt` L680

## 调用方（谁 import 它）
- cross_novel_learning_system
- ultimate_writing_enhancer
- writing_collaboration_layer

## 它依赖的 core 模块
- log_compat

## 读取的配置键
- （无）

## 相关测试
- tests/test_cross_novel_learning_contract.py
- tests/test_style_transfer_contract.py
