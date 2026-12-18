# 模块卡 · core/arc_chapter_rewrite

> 源: `core/arc_chapter_rewrite.py` · 190 行 · 卡生成于 mtime 1797341963
> 职责: 剧情弧章节复用统一重写网关的薄适配；不在此另造质量裁决。

## 入口符号（行号定位用，禁止整读源码）
- def `_generation_result` L7
- def `_reattach_findings` L16
- def `_inspect_arc_chapter_once` L27
- def `inspect_arc_chapter_with_recheck` L57
- def `rewrite_arc_chapter` L92
- def `resolve_failed_arc_chapter` L140
- def `rejected_arc_result` L166

## 调用方（谁 import 它）
- ai_controller_helpers

## 它依赖的 core 模块
- arc_rejected_commit_support
- chapter_generation_commit
- chapter_prose_view
- chapter_quality_gateway
- granular_revision_engine
- opening_fact_checks

## 读取的配置键
- （无）

## 相关测试
- tests/test_arc_accepted_side_effects.py
- tests/test_arc_quote_normalization_order.py
- tests/test_chapter_real_cas_recovery.py
- tests/test_evidence_recheck.py
- tests/test_import_cycles.py
