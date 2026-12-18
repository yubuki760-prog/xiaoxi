# 模块卡 · core/outline_traditional_generator_mixin

> 源: `core/outline_traditional_generator_mixin.py` · 701 行 · 卡生成于 mtime 1797409649
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `OutlineTraditionalGeneratorMixin` L84
- def `_ghsc_parse_supplement` L13
- def `_ghsc_append_supplement` L31
- def `_ghsc_try_supplement_once` L41
- def `_ghot_round_prompt_context` L63
- def `_ghot_response_error` L78

## 调用方（谁 import 它）
- outline_manager

## 它依赖的 core 模块
- director_enhancement_engine
- llm_utils
- outline_enhancement_engine
- outline_enhancement_result
- outline_structure_enhancer
- safe_exceptions
- scene_expression_override

## 读取的配置键
- `CHAPTERS_PER_VOLUME`
- `ENABLE_HIERARCHICAL_OUTLINE`
- `TOKEN_MAX_OUTPUT`
- `VOLUME_SPLIT_THRESHOLD`

## 相关测试
- tests/test_extended_import_cycles.py
- tests/test_outline_chapter_provenance.py
- tests/test_outline_supplement_contract.py
- tests/test_outline_traditional_response_resilience.py
- tests/test_traditional_scene_intent.py
