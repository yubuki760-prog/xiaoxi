# 模块卡 · core/self_learning_engine

> 源: `core/self_learning_engine.py` · 661 行 · 卡生成于 mtime 1797422567
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `SelfLearningEngine` L66

## 调用方（谁 import 它）
- ai_controller
- idle_learning_engine
- knowledge_manager
- self_cognition_navigator

## 它依赖的 core 模块
- config
- enhanced_event_bus
- log_compat
- self_learning_discovery_mixin
- self_learning_execution_mixin
- self_learning_experience_mixin
- self_learning_failure_mixin
- self_learning_history_support
- self_learning_initial_mixin
- self_learning_online_mixin

## 读取的配置键
- `ENABLE_SELF_LEARNING_LLM`
- `MAX_LEARNING_MINUTES`
- `PROFESSIONAL_LOG_ENABLED`
- `SAFE_TIMEOUT`

## 相关测试
- tests/test_architecture_contract.py
- tests/test_chat_learning_application_service.py
- tests/test_idle_learning_input_resilience.py
- tests/test_peripheral_boundaries_contract.py
- tests/test_record_successful_prompt_wiring.py
