# 模块卡 · core/sensitive_word_gate

> 源: `core/sensitive_word_gate.py` · 261 行 · 卡生成于 mtime 1796369763
> 职责: 合规闸：敏感词库 + 分级判定（质量增强批E）。

## 入口符号（行号定位用，禁止整读源码）
- class `SensitiveWordGate` L99
- def `normalize_platform` L56
- def `list_platforms` L62
- def `_normalize` L79
- def `_sanitize_lexicon` L84
- def `evaluate_samples` L215
- def `to_fallback_issue` L251

## 调用方（谁 import 它）
- unified_quality_pipeline

## 它依赖的 core 模块
- quality_fallback

## 读取的配置键
- （无）

## 相关测试
- tests/test_compliance_gate.py
