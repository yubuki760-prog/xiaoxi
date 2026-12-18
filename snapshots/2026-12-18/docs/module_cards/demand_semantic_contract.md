# 模块卡 · core/demand_semantic_contract

> 源: `core/demand_semantic_contract.py` · 284 行 · 卡生成于 mtime 1797270549
> 职责: 六类显式需求的确定性提取、证据合并与最终 prompt 渲染。

## 入口符号（行号定位用，禁止整读源码）
- def `_as_text` L49
- def `_split_clauses` L60
- def `_evidence_item` L66
- def `_matched_content` L78
- def `_clause_eligible` L89
- def `_is_rejected_positive_content` L97
- def `_extract_category` L104
- def `_merge_items` L125
- def `_merge_category` L138
- def `_merge_category_evidence` L162
- def `apply_deterministic_semantics` L177
- def `_render_items` L193
- def `_prompt_sections` L210
- def `_render_prompt_sections` L227
- def `is_authoring_meta_instruction` L245
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_controller_spec_extraction_mixin
- ai_controller_spec_helpers
- chapter_generation_pipeline_mixin
- dialog_analyzer
- dialog_spec_normalization
- project_creation_service

## 它依赖的 core 模块
- authoring_meta_quarantine

## 读取的配置键
- （无）

## 相关测试
- tests/test_authoring_meta_quarantine.py
- tests/test_demand_semantic_contract.py
- tests/test_demand_semantic_merge_edges.py
