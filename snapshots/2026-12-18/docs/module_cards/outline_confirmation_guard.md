# 模块卡 · core/outline_confirmation_guard

> 源: `core/outline_confirmation_guard.py` · 214 行 · 卡生成于 mtime 1796901696
> 职责: 大纲确认与写作状态提交的独立质量门禁。

## 入口符号（行号定位用，禁止整读源码）
- def `_placeholder_error` L10
- def `_chapters_content_error` L22
- def `_volume_only_error` L30
- def `validation_error` L41
- def `chapter_content_error` L56
- def `evaluate_confirmation` L70
- def `record_generated_plan` L92
- def `finish_generated_plan` L112
- def `advance_to_generated` L126
- def `advance_to_writing` L132
- def `resolve_confirmation_plan` L136
- def `authorize_writing` L155
- def `blocked` L168
- def `_legacy_current_status` L177
- def `commit_writing_state` L189
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_outline_actions_mixin
- outline_application_service
- outline_readiness_gate
- writing_authorization_runtime

## 它依赖的 core 模块
- outline_chapter_contract
- project_state_manager
- writing_state_transitions

## 读取的配置键
- （无）

## 相关测试
- tests/test_outline_chapter_provenance.py
- tests/test_writing_generation_permission.py
