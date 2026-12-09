# 模块卡 · core/demand_semantic_contract

> 源: `core/demand_semantic_contract.py` · 245 行 · 卡生成于 mtime 1796381351
> 职责: 六类显式需求的确定性提取、证据合并与最终 prompt 渲染。

## 入口符号（行号定位用，禁止整读源码）
- def `_as_text` L49
- def `_split_clauses` L60
- def `_evidence_item` L66
- def `_matched_content` L78
- def `_clause_eligible` L89
- def `_extract_category` L97
- def `_merge_items` L118
- def `_merge_category` L131
- def `_merge_category_evidence` L155
- def `apply_deterministic_semantics` L170
- def `_render_items` L186
- def `_prompt_sections` L199
- def `_render_prompt_sections` L216
- def `build_semantic_prompt_block` L234

## 调用方（谁 import 它）
- ai_controller_spec_extraction_mixin
- ai_controller_spec_helpers
- chapter_generation_pipeline_mixin
- project_creation_service

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_demand_semantic_contract.py
