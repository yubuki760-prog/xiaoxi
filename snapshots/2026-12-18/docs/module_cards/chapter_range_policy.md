# 模块卡 · core/chapter_range_policy

> 源: `core/chapter_range_policy.py` · 162 行 · 卡生成于 mtime 1797482745
> 职责: 章节生成范围与显式集合校验；不依赖控制器状态。

## 入口符号（行号定位用，禁止整读源码）
- def `contains_any` L12
- def `noncontiguous_chapter_selection` L16
- def `plan_batch_range` L35
- def `outline_exists` L47
- def `_mixed_chapter_range_conflict` L54
- def `_parsed_chapter_endpoints` L62
- def `parse_explicit_chapter_range` L70
- def `resolve_book_run_target` L90
- def `rewrite_request_params` L100
- def `explicit_target_beyond_plan` L117
- def `apply_resume_full_book_request` L135
- def `apply_full_book_writing_defaults` L144
- def `apply_batch_range` L155

## 调用方（谁 import 它）
- ai_controller_chapter_actions_mixin
- ai_controller_chapter_support
- ai_controller_helpers

## 它依赖的 core 模块
- intent_analyzer
- intent_schema

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_range_parsing.py
