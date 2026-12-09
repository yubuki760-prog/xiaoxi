# 模块卡 · core/quality_fallback

> 源: `core/quality_fallback.py` · 832 行 · 卡生成于 mtime 1796387946
> 职责: 质量兜底透明化（Quality Fallback Transparency, QFT）

## 入口符号（行号定位用，禁止整读源码）
- class `QualitySeverity` L65
- class `QualityAction` L105
- class `QualityIssueCategory` L201
- class `QualityIssue` L215
- class `QualityFallbackReport` L239
- class `QualityFallbackTracker` L311
- class `SilentFallbackDetector` L785
- def `get_chapter_exemption_tag` L125
- def `resolve_record_only` L139
- def `classify_quality_disposition` L149
- def `resolve_disposition` L180

## 调用方（谁 import 它）
- book_run_adapter
- chapter_quality_gateway
- fallback_layer
- quality_dimension_scoring_mixin
- sensitive_word_gate
- writing_collaboration_layer

## 它依赖的 core 模块
- genre_paradigm_builtins
- narrative_pacing_analyzer

## 读取的配置键
- （无）

## 相关测试
- tests/test_compliance_gate.py
