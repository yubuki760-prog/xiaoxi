# 模块卡 · core/ai_controller_chat_error_support

> 源: `core/ai_controller_chat_error_support.py` · 97 行 · 卡生成于 mtime 1796485998
> 职责: AIController 聊天、情绪、设定讨论与自定义设定辅助函数。

## 入口符号（行号定位用，禁止整读源码）
- def `_format_knowledge_item` L20
- def `_append_name_check_feedback` L26
- def `_detect_emotion_via_llm` L32
- def `_match_emotion_keywords` L68
- def `_llm_error_is_thermal_throttle` L76
- def `_llm_error_is_model_issue` L83
- def `_llm_error_is_memory_issue` L87
- def `_llm_error_is_json_parse_issue` L91
- def `_llm_error_is_refusal` L95

## 调用方（谁 import 它）
- ai_controller
- ai_controller_chat_actions_mixin

## 它依赖的 core 模块
- config
- safe_exceptions

## 读取的配置键
- `LLM_EMOTION_DETECTION_ENABLED`

## 相关测试
- （无，新增功能须补）
