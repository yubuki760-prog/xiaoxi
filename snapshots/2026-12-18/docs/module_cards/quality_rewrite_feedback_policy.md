# 模块卡 · core/quality_rewrite_feedback_policy

> 源: `core/quality_rewrite_feedback_policy.py` · 159 行 · 卡生成于 mtime 1797407558
> 职责: 重写反馈筛选：证据未解/数据缺失通知不能冒充可执行的正文修改指令。

## 入口符号（行号定位用，禁止整读源码）
- def `is_non_actionable_notice` L22
- def `actionable_parts` L32
- def `filter_feedback_text` L36
- def `has_actionable_feedback` L43
- def `_audit_repetition_findings` L54
- def `_has_mechanical_repetition` L63
- def `_repetition_location` L71
- def `_evidence_snippets` L79
- def `_repetition_detail` L87
- def `_repetition_findings` L107
- def `repetition_rewrite_instruction` L114
- def `_without_unresolved_evidence_notices` L129
- def `inspection_for_rewrite` L143

## 调用方（谁 import 它）
- chapter_quality_gateway
- chapter_rewrite_feedback_composer
- chapter_rewrite_guide_feedback
- quality_feedback_builder

## 它依赖的 core 模块
- chapter_length_completion_plan

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_length_completion_plan.py
- tests/test_lore_revelation_evidence.py
