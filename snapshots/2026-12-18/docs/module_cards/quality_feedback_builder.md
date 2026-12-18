# 模块卡 · core/quality_feedback_builder

> 源: `core/quality_feedback_builder.py` · 137 行 · 卡生成于 mtime 1797311937
> 职责: 章节重写反馈的证据格式化：保留位置、原文片段与可执行建议。

## 入口符号（行号定位用，禁止整读源码）
- def `first_value` L7
- def `detailed_feedback` L15
- def `detailed_parts` L33
- def `_raw_issue_items` L44
- def `_unique_issue_parts` L56
- def `issue_parts` L69
- def `_length_instruction` L73
- def `_priority_rank` L79
- def `feedback_parts` L89
- def `with_previous_draft` L101
- def `build_targeted_feedback` L118

## 调用方（谁 import 它）
- chapter_quality_gateway
- chapter_rewrite_feedback_composer
- chapter_rewrite_guide_feedback
- quality_annotations

## 它依赖的 core 模块
- chapter_length_rewrite_guidance
- quality_rewrite_feedback_policy

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_rewrite_evidence_policy.py
- tests/test_lore_revelation_evidence.py
- tests/test_quality_rewrite_feedback_priority.py
