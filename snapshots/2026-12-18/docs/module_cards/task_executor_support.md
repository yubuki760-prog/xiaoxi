# 模块卡 · core/task_executor_support

> 源: `core/task_executor_support.py` · 189 行 · 卡生成于 mtime 1797420762
> 职责: TaskExecutor 的纯归一化与副作用辅助；不改变任务状态语义。

## 入口符号（行号定位用，禁止整读源码）
- def `safe_prompt` L10
- def `chapter_number` L14
- def `total_chapters` L21
- def `raw_total_chapters` L28
- def `normalize_generation_result` L36
- def `result_summary` L42
- def `pending_task_id` L60
- def `resume_end_chapter` L67
- def `outline_failure` L78
- def `outline_review_data` L86
- def `outline_review_explanation` L97
- def `run_actions` L105
- def `multi_response` L123
- def `parse_lore_updates` L144
- def `apply_character_lore_updates` L158
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- task_executor

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
