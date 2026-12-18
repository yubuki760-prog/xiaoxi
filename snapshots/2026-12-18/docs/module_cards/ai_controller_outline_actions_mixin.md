# 模块卡 · core/ai_controller_outline_actions_mixin

> 源: `core/ai_controller_outline_actions_mixin.py` · 381 行 · 卡生成于 mtime 1797245403
> 职责: AIController 大纲生成、确认、恢复与写作就绪 Mixin。

## 入口符号（行号定位用，禁止整读源码）
- class `AIOutlineActionMixin` L78

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- ai_controller_outline_support
- ai_controller_recovery_support
- config
- dialogue_state
- fallback_trace
- intent_schema
- outline_confirmation_guard
- project_layout
- prompt_manager
- safe_exceptions

## 读取的配置键
- `NOVEL_PROJECTS_DIR`

## 相关测试
- tests/test_chapter_intent_params_integrity.py
- tests/test_chapter_range_explicit_input.py
- tests/test_outline_application_service.py
- tests/test_outline_confirmation_quality_gate.py
- tests/test_recovery_control_application_service.py
