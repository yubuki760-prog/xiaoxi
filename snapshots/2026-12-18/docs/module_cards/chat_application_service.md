# 模块卡 · core/chat_application_service

> 源: `core/chat_application_service.py` · 833 行 · 卡生成于 mtime 1797424439
> 职责: 聊天、设定讨论、自定义设定与情绪上下文的应用服务。

## 入口符号（行号定位用，禁止整读源码）
- class `PendingCustomSettingStore` L121
- class `ChatApplicationService` L257
- class `ControllerChatPorts` L711
- def `_chat_intent_hint` L45
- def `_chat_output_params` L57
- def `format_knowledge_context` L71
- def `_thermal_llm_error` L75
- def `_resource_format_policy_error` L88
- def `friendly_llm_error` L98
- def `write_custom_settings` L192
- def `_register_in_ledger` L236
- def `chat_service_for` L828

## 调用方（谁 import 它）
- ai_controller_chat_actions_mixin
- project_creation_service

## 它依赖的 core 模块
- chat_app_input_support
- config
- json_utils
- message_element_extractor
- offline_fallback_engine
- paths
- safe_exceptions
- setting_ledger_manager

## 读取的配置键
- `CHAT_MAX_OUTPUT_TOKENS`
- `CHAT_TIMEOUT`
- `LLM_COOLDOWN_SECONDS`
- `LLM_EMOTION_DETECTION_ENABLED`
- `MAX_OUTPUT_TOKENS`
- `MODEL_NAME`
- `REQUEST_TIMEOUT`

## 相关测试
- tests/test_architecture_contract.py
- tests/test_chat_application_input_resilience.py
- tests/test_chat_learning_application_service.py
- tests/test_peripheral_boundaries_contract.py
