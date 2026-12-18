# 模块卡 · core/chapter_revision_action_policy

> 源: `core/chapter_revision_action_policy.py` · 149 行 · 卡生成于 mtime 1797405180
> 职责: 把反复出现的抽象质量问题转成可观察的剧情修订动作。

## 入口符号（行号定位用，禁止整读源码）
- def `_issue_text` L33
- def `agency_verification_instruction` L42
- def `future_resource_instruction` L69
- def `premature_event_instruction` L81
- def `proactive_story_requirement` L110
- def `compose_action_instructions` L144

## 调用方（谁 import 它）
- chapter_quality_decision
- chapter_rewrite_feedback_composer
- chapter_rewrite_guide_feedback
- plot_arc_generator
- plot_flow_session

## 它依赖的 core 模块
- chapter_verification_policy

## 读取的配置键
- （无）

## 相关测试
- tests/test_arc_beat_budget.py
- tests/test_chapter_revision_action_policy.py
