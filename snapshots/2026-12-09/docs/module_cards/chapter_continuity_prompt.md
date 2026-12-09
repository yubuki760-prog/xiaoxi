# 模块卡 · core/chapter_continuity_prompt

> 源: `core/chapter_continuity_prompt.py` · 116 行 · 卡生成于 mtime 1796796097
> 职责: 上章衔接提示与跨章连续性候选。

## 入口符号（行号定位用，禁止整读源码）
- def `previous_ending_prompt_block` L8
- def `_evidence` L19
- def `_body_subject` L23
- def `_body_signals` L30
- def `_body_sides` L41
- def `_chapter_names` L55
- def `_drift_pair` L62
- def `_chapter_name_findings` L71
- def `_name_drift` L93
- def `semantic_continuity_candidates` L101
- def `merge_semantic_findings` L112

## 调用方（谁 import 它）
- book_final_audit
- chapter_prompt_assembly_mixin

## 它依赖的 core 模块
- book_narrative_candidates
- quality_density_findings

## 读取的配置键
- （无）

## 相关测试
- tests/test_identity_continuity_findings.py
