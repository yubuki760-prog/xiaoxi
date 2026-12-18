# 模块卡 · core/ai_controller_chapter_support

> 源: `core/ai_controller_chapter_support.py` · 522 行 · 卡生成于 mtime 1797487175
> 职责: AIController 章节动作的无状态辅助函数。

## 入口符号（行号定位用，禁止整读源码）
- def `_safe_get_task_plan` L54
- def `_chapter_rewrite_dir` L64
- def `_backup_chapters_for_rewrite` L71
- def `_delete_chapter_dirs` L90
- def `_parse_agent_plan` L112
- def `_dispatch_agent_action` L125
- def `_resume_collect_pending` L147
- def `_resume_next_chapter` L153
- def `_resume_interrupt_check` L159
- def `_resume_health_gate` L165
- def `_resume_batch_end` L171
- def `_chapter_eval_resolve_targets` L180
- def `_chapter_eval_current_task_id` L196
- def `_chapter_eval_load_task_plan` L200
- def `_chapter_eval_read_body` L210
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller
- ai_controller_chapter_actions_mixin
- ai_controller_chapter_actions_support
- ai_controller_runtime_mixin

## 它依赖的 core 模块
- chapter_range_policy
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
- tests/test_legacy_chapter_rewrite_backup.py
