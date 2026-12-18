# 模块卡 · core/quality_result_merger

> 源: `core/quality_result_merger.py` · 180 行 · 卡生成于 mtime 1797416108
> 职责: AI 质检结果合并：分块汇总、完整/异常结果落盘与开篇终审字段提升。

## 入口符号（行号定位用，禁止整读源码）
- def `finish_chunk_results` L12
- def `_apply_result_coverage` L18
- def `_merge_incomplete_ai_result` L23
- def `_record_unevaluated` L40
- def `_is_not_evaluated` L47
- def `_merge_complete_ai_result` L53
- def `_pending_not_evaluated_items` L84
- def `_not_evaluated_rows` L92
- def `_append_not_evaluated_item` L100
- def `append_not_evaluated` L111
- def `_promote_opening_special_result` L125
- def `_promote_required_results_evidence` L135
- def `_merge_required_results` L154
- def `merge_ai_result` L168

## 调用方（谁 import 它）
- quality_inspection_runtime

## 它依赖的 core 模块
- quality_context_assembler

## 读取的配置键
- （无）

## 相关测试
- tests/test_opening_semantic_llm.py
