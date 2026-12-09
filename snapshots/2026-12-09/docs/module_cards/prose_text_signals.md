# 模块卡 · core/prose_text_signals

> 源: `core/prose_text_signals.py` · 687 行 · 卡生成于 mtime 1796665104
> 职责: N3 确定性文本信号（生产薄封装，源自 N0 离线原型）。

## 入口符号（行号定位用，禁止整读源码）
- def `_sha256_bytes` L33
- def `_normalize_text` L37
- def `_paragraphs` L41
- def `_sentences` L67
- def `_scene_exemption` L128
- def `_severity` L139
- def `_dialogue_ratio` L147
- def `_sentence_length` L154
- def `_mean_variance` L158
- def `_base_stats` L166
- def `_window_count` L197
- def `_make_window_candidate` L203
- def `_overlaps_selected` L228
- def `_window_candidates` L232
- def `_normalize_paragraph_tags` L262
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_generation_pipeline_mixin
- chapter_quality_gateway
- prose_cold_reader
- prose_signal_hints

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_prose_signal_hints.py
- tests/test_prose_text_signals.py
