# 模块卡 · core/quality_opening_check_mixin

> 源: `core/quality_opening_check_mixin.py` · 451 行 · 卡生成于 mtime 1797361551
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `QualityOpeningCheckMixin` L43
- def `normalize_genre_tags` L10
- def `opening_quality_applicable` L22

## 调用方（谁 import 它）
- quality_check_envelope_support
- quality_inspector

## 它依赖的 core 模块
- chapter_prose_view
- llm_utils
- opening_chapter_engine
- opening_fact_checks
- opening_scorer
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_opening_merge_finite_scores.py
- tests/test_quality_missing_score_semantics.py
- tests/test_quality_score_coverage.py
