# 模块卡 · core/reader_engagement_models

> 源: `core/reader_engagement_models.py` · 371 行 · 卡生成于 mtime 1797337795
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `EngagementProfile` L45
- class `ReaderState` L105
- class `EngagementCurvePoint` L152
- class `EngagementCurve` L179
- class `DisengagementPoint` L231
- class `DisengagementRisk` L258
- class `ChapterHookQuality` L300
- class `ChapterCliffhangerQuality` L337
- def `_score` L24
- def `_valid_points` L32

## 调用方（谁 import 它）
- reader_engagement_estimation_mixin
- reader_engagement_simulator

## 它依赖的 core 模块
- reader_engagement_constants

## 读取的配置键
- （无）

## 相关测试
- tests/test_reader_engagement_input_resilience.py
- tests/test_reader_engagement_resilience.py
