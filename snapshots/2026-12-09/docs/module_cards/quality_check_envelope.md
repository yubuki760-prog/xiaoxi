# 模块卡 · core/quality_check_envelope

> 源: `core/quality_check_envelope.py` · 155 行 · 卡生成于 mtime 1796744420
> 职责: 旧检查项分数到统一 envelope 的真实性收口。

## 入口符号（行号定位用，禁止整读源码）
- def `_valid_numeric` L18
- def `_write_check_envelope` L23
- def `apply_check_envelope` L44
- def `_read_comprehensive_analysis` L51
- def `_apply_comprehensive_score` L72
- def `_low_coverage` L99
- def `_has_no_evaluated_weight` L106
- def `_unverified_without_score` L110
- def `_set_low_coverage_status` L116
- def `_set_quality_status` L123
- def `apply_comprehensive_envelope` L142

## 调用方（谁 import 它）
- quality_inspector

## 它依赖的 core 模块
- quality_check_envelope_support
- quality_dimension_score
- quality_scoring_rules

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_check_envelope.py
