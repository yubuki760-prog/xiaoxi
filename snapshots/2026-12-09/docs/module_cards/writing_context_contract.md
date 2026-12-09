# 模块卡 · core/writing_context_contract

> 源: `core/writing_context_contract.py` · 198 行 · 卡生成于 mtime 1796395292
> 职责: 写作上下文纯函数：近因摘要、反馈归一、偏好渲染与风格锚点。

## 入口符号（行号定位用，禁止整读源码）
- class `ContextBudget` L17
- class `NormalizedWritingContext` L25
- def `select_recent_summaries` L69
- def `_wc_usable_summaries` L84
- def `_try_add_old_summary` L97
- def `_summary_cost` L110
- def `normalize_feedback` L114
- def `_append_unique_feedback` L131
- def `_feedback_item` L142
- def `_first_text` L154
- def `extract_style_anchor` L158
- def `render_reference_materials` L172
- def `apply_context_budget` L185

## 调用方（谁 import 它）
- chapter_prompt_assembly_mixin
- context_builder

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_task9_split_quality.py
- tests/test_writing_context_contract.py
