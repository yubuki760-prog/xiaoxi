# 模块卡 · core/self_learning_engine

> 源: `core/self_learning_engine.py` · 2519 行 · 卡生成于 mtime 1791978330
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `SelfLearningEngine` L57

## 调用方（谁 import 它）
- ai_controller
- idle_learning_engine
- knowledge_manager
- self_cognition_navigator

## 它依赖的 core 模块
- code_executor
- config
- enhanced_event_bus
- json_utils
- log_compat
- permanent_memory
- safe_exceptions
- safe_io
- safe_utils

## 读取的配置键
- `ENABLE_SELF_LEARNING_LLM`
- `KNOWLEDGE_BASE_DIR`
- `LLM_GENERAL_LEARNING_STEP_ENABLED`
- `MAX_LEARNING_MINUTES`
- `MIN_SEARCH_QUALITY`
- `PROFESSIONAL_LOG_ENABLED`
- `SAFE_TIMEOUT`
- `TASK_TRACKING_DIR`
- `VECTOR_STORE_DIR`

## 相关测试
- tests/test_record_successful_prompt_wiring.py
