# 模块卡 · core/ai_controller_intent_state_mixin

> 源: `core/ai_controller_intent_state_mixin.py` · 835 行 · 卡生成于 mtime 1796837847
> 职责: AIController 意图校准、状态上下文与前置确认 Mixin。

## 入口符号（行号定位用，禁止整读源码）
- class `AIIntentStateMixin` L88

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- ai_controller_creation_helpers
- ai_controller_intent_support
- ai_controller_outline_support
- config
- dialogue_state
- fallback_trace
- intent_schema
- project_state_manager
- safe_exceptions
- safe_utils

## 读取的配置键
- `INTENT_ORCHESTRATOR_ENABLED`
- `INTENT_ORCHESTRATOR_MIN_CHARS`
- `INTENT_ORCHESTRATOR_MIN_CONFIDENCE`
- `INTENT_ORCHESTRATOR_TIMEOUT`
- `PRECOND_FLAG`
- `STATE_DIR`

## 相关测试
- tests/test_history_state_support_integrity.py
- tests/test_legacy_self_portrait_evidence.py
