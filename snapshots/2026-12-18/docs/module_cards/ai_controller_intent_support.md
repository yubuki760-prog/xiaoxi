# 模块卡 · core/ai_controller_intent_support

> 源: `core/ai_controller_intent_support.py` · 329 行 · 卡生成于 mtime 1797237589
> 职责: AIController 意图识别、状态上下文与前置条件辅助函数。

## 入口符号（行号定位用，禁止整读源码）
- class `DialogueState` L13
- class `Intent` L21
- def `_self_heal_chitchat_streak` L69
- def `_resolve_current_task_state` L97
- def `_score_writing_keywords` L107
- def `_resolve_corrected_intent` L141
- def `_recognize_intent_scores` L148
- def `_narrative_intent_project_context` L155
- def `_narrative_intent_parse_json` L167
- def `_narrative_intent_normalize` L182
- def `_build_intent_context_capabilities` L197
- def `_build_intent_context_learning` L210
- def `_build_intent_context_self_awareness` L225
- def `_build_intent_context_cognition` L255
- def `_state_ctx_plan_by_task` L273
- def `_state_ctx_plan_by_project` L284
- def `_state_ctx_real_status` L301
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_intent_state_mixin

## 它依赖的 core 模块
- ai_controller_creation_helpers
- meta_cognition_engine
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_intent_state_context_integrity.py
