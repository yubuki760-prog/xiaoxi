# 模块卡 · core/chapter_length_rewrite_guidance

> 源: `core/chapter_length_rewrite_guidance.py` · 110 行 · 卡生成于 mtime 1797423118
> 职责: 把篇幅审计转成可执行的真实场景扩写/压缩指令。

## 入口符号（行号定位用，禁止整读源码）
- def `_length_from_issue_rows` L8
- def `_audit_length` L24
- def `_length_data` L37
- def `_scene_result_text` L46
- def `_planned_outline` L56
- def `_required_scene_texts` L63
- def `_compression_required_results` L70
- def `_compression_instruction` L81
- def `length_rewrite_instruction` L96

## 调用方（谁 import 它）
- chapter_rewrite_guide_feedback
- quality_feedback_builder

## 它依赖的 core 模块
- chapter_length_completion_plan

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_length_compression_budget.py
