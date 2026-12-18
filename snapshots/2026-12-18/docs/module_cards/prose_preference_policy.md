# 模块卡 · core/prose_preference_policy

> 源: `core/prose_preference_policy.py` · 189 行 · 卡生成于 mtime 1797269801
> 职责: 自然写作可选能力的保守默认值与显式覆盖。

## 入口符号（行号定位用，禁止整读源码）
- class `ProseSettings` L48
- def `_config_value` L31
- def `_as_bool` L35
- def `_normalize_overrides` L75
- def `_merged_values` L82
- def `_bounded_spans` L105
- def `load_project_overrides` L112
- def `save_project_overrides` L126
- def `resolve_settings` L143
- def `strong_absurd_prompt_line` L171
- def `preference_learning_allowed` L186

## 调用方（谁 import 它）
- chapter_prompt_context_mixin
- gui_prose_settings
- outline_constraint_mixin
- prose_cold_reader
- prose_reading_app
- prose_style_policy
- reasoning_engine

## 它依赖的 core 模块
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_gui_prose_settings.py
- tests/test_prose_cold_read_advanced_signals.py
- tests/test_prose_policy_config_and_import_fallback.py
- tests/test_prose_preference_learning.py
- tests/test_prose_preference_policy.py
