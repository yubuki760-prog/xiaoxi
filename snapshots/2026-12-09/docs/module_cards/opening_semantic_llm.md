# 模块卡 · core/opening_semantic_llm

> 源: `core/opening_semantic_llm.py` · 221 行 · 卡生成于 mtime 1791751475
> 职责: 开篇评分 · LLM 真语义层（三层校验之第三层）

## 入口符号（行号定位用，禁止整读源码）
- def `build_semantic_prompt` L65
- def `validate_semantic_output` L117
- def `run_semantic_llm_scoring` L164

## 调用方（谁 import 它）
- opening_scorer

## 它依赖的 core 模块
- llm_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_opening_semantic_llm.py
- tests/test_opening_version_registry.py
- tests/test_semantic_llm_envelope_contract.py
- tests/test_semantic_prompt_hardening.py
