# 模块卡 · core/opening_semantic_llm

> 源: `core/opening_semantic_llm.py` · 254 行 · 卡生成于 mtime 1797069348
> 职责: 开篇评分 · LLM 真语义层（三层校验之第三层）

## 入口符号（行号定位用，禁止整读源码）
- def `_format_chapter_outline` L66
- def `build_semantic_prompt` L79
- def `_normalize_semantic_scores` L131
- def `_normalize_semantic_lists` L149
- def `_normalize_semantic_confidence` L161
- def `validate_semantic_output` L172
- def `_restore_json_object` L194
- def `run_semantic_llm_scoring` L210

## 调用方（谁 import 它）
- opening_scorer

## 它依赖的 core 模块
- llm_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_opening_semantic_finite_numbers.py
- tests/test_opening_semantic_llm.py
- tests/test_opening_version_registry.py
- tests/test_semantic_llm_envelope_contract.py
- tests/test_semantic_prompt_hardening.py
