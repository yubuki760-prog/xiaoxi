# 模块卡 · core/ai_controller_chat_support

> 源: `core/ai_controller_chat_support.py` · 459 行 · 卡生成于 mtime 1797418015
> 职责: AIController 聊天、情绪、设定讨论与自定义设定辅助函数。

## 入口符号（行号定位用，禁止整读源码）
- def `_setting_discussion_extract_spec` L13
- def `_setting_discussion_save_last_spec` L36
- def `_setting_discussion_build_guide` L48
- def `_setting_discussion_llm_reply` L80
- def `_custom_setting_maybe_redirect` L97
- def `_custom_setting_llm_extract` L109
- def `_custom_setting_fallback_reply` L148
- def `_custom_setting_get_plan` L157
- def `_custom_setting_write_file` L167
- def `_chat_dynamic_context` L190
- def `_chat_intent_hint` L222
- def `_chat_output_params` L234
- def `_chat_build_messages` L251
- def `_chat_budget_remain` L271
- def `_chat_cooldown_wait` L280
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- config
- message_element_extractor
- offline_fallback_engine
- safe_exceptions

## 读取的配置键
- `CHAT_MAX_OUTPUT_TOKENS`
- `CHAT_TIMEOUT`
- `LLM_COOLDOWN_SECONDS`
- `MAX_OUTPUT_TOKENS`
- `REQUEST_TIMEOUT`

## 相关测试
- tests/test_chat_support_input_resilience.py
