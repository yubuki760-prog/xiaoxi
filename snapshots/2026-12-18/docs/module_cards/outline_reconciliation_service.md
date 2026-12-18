# 模块卡 · core/outline_reconciliation_service

> 源: `core/outline_reconciliation_service.py` · 178 行 · 卡生成于 mtime 1797432120
> 职责: 生成前的本章章纲对账服务：只读前章，返回可审计的规划覆盖视图。

## 入口符号（行号定位用，禁止整读源码）
- def `_previous_body` L21
- def `_outline_from_project_file` L28
- def `_resolve_outline` L47
- def `_reconciliation_prompt` L63
- def `_chapter_number` L78
- def `_replace_reconciled_row` L89
- def `_model_reconciliation` L93
- def `reconcile_gateway_outline` L111
- def `sync_live_chapter_context` L142
- def `apply_gateway_outline_reconciliation` L158

## 调用方（谁 import 它）
- chapter_generation_pipeline_mixin
- chapter_quality_gateway
- context_builder
- plot_arc_generator

## 它依赖的 core 模块
- arc_outline_context
- json_utils
- outline_previous_reconciliation
- outline_reconciliation_arc_sync
- verified_previous_context

## 读取的配置键
- （无）

## 相关测试
- tests/test_outline_arc_context_sync.py
- tests/test_outline_previous_reconciliation.py
- tests/test_outline_reconciliation_gateway_wiring.py
- tests/test_outline_reconciliation_wiring.py
