# 模块卡 · core/arc_beat_repetition_guard

> 源: `core/arc_beat_repetition_guard.py` · 124 行 · 卡生成于 mtime 1797407665
> 职责: Beat 入章前的高置信自我复制检查。

## 入口符号（行号定位用，禁止整读源码）
- def `self_repetition_findings` L21
- def `has_self_repetition` L33
- def `_eligible_old_paragraphs` L37
- def `_is_cross_segment_finding` L44
- def `_shared_sequence_finding` L52
- def `cross_segment_repetition_findings` L78
- def `has_cross_segment_repetition` L98
- def `accepted_previous_duplicate` L102
- def `content_is_duplicate` L114

## 调用方（谁 import 它）
- plot_arc_generator
- plot_flow_session

## 它依赖的 core 模块
- adjacent_chapter_review
- chapter_text_audit
- chapter_text_risk_signals

## 读取的配置键
- （无）

## 相关测试
- tests/test_accepted_chapter_replay_guard.py
- tests/test_chapter_text_risk_signals.py
