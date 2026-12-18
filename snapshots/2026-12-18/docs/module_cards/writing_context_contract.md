# 模块卡 · core/writing_context_contract

> 源: `core/writing_context_contract.py` · 241 行 · 卡生成于 mtime 1797510069
> 职责: 写作上下文纯函数：近因摘要、反馈归一、偏好渲染与风格锚点。

## 入口符号（行号定位用，禁止整读源码）
- class `ContextBudget` L19
- class `NormalizedWritingContext` L27
- def `select_recent_summaries` L71
- def `_chapter_number` L86
- def `_wc_marked_summary` L99
- def `_wc_usable_summaries` L109
- def `_try_add_old_summary` L128
- def `_summary_cost` L141
- def `_feedback_limit` L145
- def `_feedback_rows` L152
- def `normalize_feedback` L158
- def `_append_unique_feedback` L174
- def `_feedback_item` L185
- def `_first_text` L197
- def `extract_style_anchor` L201
- def `render_reference_materials` L215
- def `apply_context_budget` L228
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_prompt_assembly_mixin
- context_builder

## 它依赖的 core 模块
- verified_previous_context

## 读取的配置键
- （无）

## 相关测试
- tests/test_task9_split_quality.py
- tests/test_verified_previous_context_stale_marks.py
- tests/test_writing_context_contract.py
- tests/test_writing_context_input_bounds.py
