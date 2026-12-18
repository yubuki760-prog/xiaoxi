# 模块卡 · core/quality_check_envelope_support

> 源: `core/quality_check_envelope_support.py` · 183 行 · 卡生成于 mtime 1797399041
> 职责: 旧检查项评分收集；权重只覆盖已注册检查，不冒充文学十维覆盖。

## 入口符号（行号定位用，禁止整读源码）
- class `CheckScoreState` L27
- def `check_result` L37
- def `invalid_check` L43
- def `recorded_missing` L53
- def `suppress_score` L61
- def `record_unverified` L67
- def `is_not_applicable` L75
- def `_opening_quality_applicable` L82
- def `result_missing` L101
- def `_suppress_unapplicable_check` L111
- def `_record_invalid_score` L123
- def `apply_registered_check` L135
- def `collect_enhancement_scores` L165
- def `collect_check_scores` L175

## 调用方（谁 import 它）
- quality_check_envelope

## 它依赖的 core 模块
- quality_dimension_score
- quality_opening_check_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_quality_check_envelope.py
- tests/test_quality_score_coverage.py
