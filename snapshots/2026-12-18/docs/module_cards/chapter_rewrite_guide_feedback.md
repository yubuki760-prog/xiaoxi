# 模块卡 · core/chapter_rewrite_guide_feedback

> 源: `core/chapter_rewrite_guide_feedback.py` · 129 行 · 卡生成于 mtime 1797421096
> 职责: 重写反馈的统一后置组装：篇幅、相邻承接、重复约束与原稿挂载。

## 入口符号（行号定位用，禁止整读源码）
- def `_is_cross_chapter_finding` L14
- def `_cross_chapter_findings` L23
- def `_prepend_instruction` L34
- def `_append_instruction` L38
- def `_next_chapter_guard` L42
- def `_assemble_instructions` L61
- def `_append_draft` L79
- def `_scene_reset_without_draft` L91
- def `compose_rewrite_feedback` L109

## 调用方（谁 import 它）
- chapter_quality_gateway

## 它依赖的 core 模块
- adjacent_chapter_review
- adjacent_continuity_instructions
- arc_outline_context
- chapter_length_rewrite_guidance
- chapter_required_result_feedback
- chapter_revision_action_policy
- quality_feedback_builder
- quality_rewrite_feedback_policy

## 读取的配置键
- （无）

## 相关测试
- tests/test_adjacent_chapter_continuity.py
- tests/test_arc_next_chapter_boundary.py
- tests/test_chapter_application_service.py
- tests/test_chapter_length_compression_budget.py
- tests/test_chapter_revision_action_policy.py
