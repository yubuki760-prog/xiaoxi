# 模块卡 · core/adjacent_chapter_review

> 源: `core/adjacent_chapter_review.py` · 251 行 · 卡生成于 mtime 1797504156
> 职责: 相邻章结尾→开头的场景承接复核；不替代全书文学冷读。

## 入口符号（行号定位用，禁止整读源码）
- def `_accepted_state_matches` L22
- def `load_previous_accepted_body` L34
- def `_prompt` L55
- def `_valid_quote` L77
- def `_has_explicit_transition` L82
- def `_base` L97
- def `_adjudicate_one` L109
- def `_unique_breaks` L126
- def `adjudicate_adjacent_continuity` L140
- def `register_task` L175
- def `check_adjacent_continuity_ai` L204
- def `apply_adjacent_continuity_gate` L222
- def `_append_confirmed_issues` L235
- def `_append_unverified_rows` L246

## 调用方（谁 import 它）
- arc_beat_repetition_guard
- chapter_quality_decision
- chapter_rewrite_guide_feedback
- quality_inspection_runtime

## 它依赖的 core 模块
- adjacent_continuity_instructions
- chapter_scene_state_reset
- quality_quote_evidence

## 读取的配置键
- （无）

## 相关测试
- tests/test_adjacent_chapter_continuity.py
