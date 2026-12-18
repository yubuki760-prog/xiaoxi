# 模块卡 · core/outline_reconciliation_arc_sync

> 源: `core/outline_reconciliation_arc_sync.py` · 124 行 · 卡生成于 mtime 1797530229
> 职责: 单章对账结果向剧情弧、节拍与后续提示词上下文的同步。

## 入口符号（行号定位用，禁止整读源码）
- def `_arc_revision_inputs` L13
- def `_replace_arc_chapter_rows` L25
- def `_remaining_beats` L33
- def `_continuity_audit` L42
- def `apply_reconciliation_to_arc` L49
- def `_context_rows` L67
- def `_remaining_items` L78
- def `_synced_outline` L85
- def `_sync_context_world` L94
- def `sync_reconciled_chapter_context` L104

## 调用方（谁 import 它）
- outline_reconciliation_service

## 它依赖的 core 模块
- outline_reconciliation_render

## 读取的配置键
- （无）

## 相关测试
- tests/test_outline_reconciliation_gateway_wiring.py
- tests/test_writing_context_contract.py
