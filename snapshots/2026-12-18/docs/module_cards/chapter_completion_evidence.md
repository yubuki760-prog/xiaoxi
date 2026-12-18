# 模块卡 · core/chapter_completion_evidence

> 源: `core/chapter_completion_evidence.py` · 84 行 · 卡生成于 mtime 1797436372
> 职责: 全书完成前的章节状态、进度与正文缺口核对。

## 入口符号（行号定位用，禁止整读源码）
- def `_tracker_completed_numbers` L5
- def `missing_from_progress` L21
- def `_formal_accepted_state` L40
- def `_labeled_text_complete` L47
- def `_merge_checked_chapter` L57
- def `missing_accepted_chapters` L70

## 调用方（谁 import 它）
- ai_controller_helpers
- chapter_accepted_effects

## 它依赖的 core 模块
- chapter_state_store
- project_layout
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_task6_executor_quality.py
