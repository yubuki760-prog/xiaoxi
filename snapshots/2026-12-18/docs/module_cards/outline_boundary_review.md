# 模块卡 · core/outline_boundary_review

> 源: `core/outline_boundary_review.py` · 300 行 · 卡生成于 mtime 1797516761
> 职责: 未来章事件边界审查：提前兑现或破坏后续核心事件必须可定位、可解释。

## 入口符号（行号定位用，禁止整读源码）
- def `_number` L18
- def `_chapters` L25
- def `future_outline_rows` L31
- def `_row_brief` L35
- def `_prompt` L44
- def `_quote_found` L66
- def `_record_text` L74
- def `_pick` L78
- def `_record_base` L86
- def `_semantic_boundary_result` L100
- def `_precheck` L113
- def `_classify` L125
- def `unavailable` L140
- def `_boundary_buckets` L148
- def `_scene_variants` L166
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_quality_decision
- quality_inspection_runtime

## 它依赖的 core 模块
- outline_boundary_semantics
- outline_chapter_rows

## 读取的配置键
- （无）

## 相关测试
- tests/test_outline_boundary_review.py
- tests/test_outline_volume_normalisation.py
