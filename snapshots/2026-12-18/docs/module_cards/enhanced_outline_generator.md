# 模块卡 · core/enhanced_outline_generator

> 源: `core/enhanced_outline_generator.py` · 301 行 · 卡生成于 mtime 1797197251
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `EnhancedOutlineGenerator` L39
- def `validate_outline_structure` L17
- def `_positive_outline_int` L273
- def `_sync_outline_numeric_fields` L279

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- project_template_generator

## 它依赖的 core 模块
- config
- llm_utils
- paths
- prompt_builder
- quality_inspector
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_doubao_validate_outline_phantom.py
- tests/test_enhanced_outline_finalize_integrity.py
- tests/test_legacy_prompt_render.py
- tests/test_record_successful_prompt_wiring.py
