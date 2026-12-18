# 模块卡 · core/quality_fallback

> 源: `core/quality_fallback.py` · 836 行 · 卡生成于 mtime 1796916560
> 职责: 质量兜底透明化（Quality Fallback Transparency, QFT）

## 入口符号（行号定位用，禁止整读源码）
- class `QualitySeverity` L65
- class `QualityAction` L105
- class `QualityIssueCategory` L205
- class `QualityIssue` L219
- class `QualityFallbackReport` L243
- class `QualityFallbackTracker` L315
- class `SilentFallbackDetector` L789
- def `get_chapter_exemption_tag` L125
- def `resolve_record_only` L139
- def `classify_quality_disposition` L149
- def `resolve_disposition` L182

## 调用方（谁 import 它）
- book_run_adapter
- chapter_quality_decision
- chapter_quality_gateway_rewrite
- fallback_layer
- quality_decision_evidence
- quality_decision_required_results
- quality_dimension_scoring_mixin
- quality_scene_structure_check
- sensitive_word_gate
- writing_collaboration_layer

## 它依赖的 core 模块
- genre_paradigm_builtins
- narrative_pacing_analyzer

## 读取的配置键
- （无）

## 相关测试
- tests/test_compliance_gate.py
- tests/test_quality_evaluation_repair_disposition.py
- tests/test_rewrite_candidate_selection.py
