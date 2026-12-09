# 模块卡 · core/ai_controller_chapter_support

> 源: `core/ai_controller_chapter_support.py` · 452 行 · 卡生成于 mtime 1796534187
> 职责: AIController 章节动作的无状态辅助函数。

## 入口符号（行号定位用，禁止整读源码）
- def `_safe_get_task_plan` L16
- def `_delete_chapter_dirs` L26
- def `_parse_agent_plan` L42
- def `_dispatch_agent_action` L55
- def `_resume_collect_pending` L77
- def `_resume_next_chapter` L83
- def `_resume_interrupt_check` L89
- def `_resume_health_gate` L95
- def `_resume_batch_end` L101
- def `_chapter_eval_resolve_targets` L110
- def `_chapter_eval_current_task_id` L126
- def `_chapter_eval_load_task_plan` L130
- def `_chapter_eval_read_body` L140
- def `_chapter_eval_narrative_context` L155
- def `_chapter_eval_load_quality_rules` L195
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_chapter_actions_mixin
- ai_controller_runtime_mixin

## 它依赖的 core 模块
- config
- fallback_trace
- project_layout
- quality_scoring_rules
- recovery_control_application_service
- safe_exceptions
- setting_reconciliation
- writing_quality_tracker

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
