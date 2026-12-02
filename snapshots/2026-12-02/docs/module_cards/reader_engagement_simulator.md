# 模块卡 · core/reader_engagement_simulator

> 源: `core/reader_engagement_simulator.py` · 3543 行 · 卡生成于 mtime 1791969366
> 职责: 读者沉浸模拟器（V7.15-1）。

## 入口符号（行号定位用，禁止整读源码）
- class `EngagementProfile` L361
- class `ReaderState` L424
- class `EngagementCurvePoint` L475
- class `EngagementCurve` L502
- class `DisengagementPoint` L558
- class `DisengagementRisk` L585
- class `ChapterHookQuality` L631
- class `ChapterCliffhangerQuality` L672
- class `ReaderEngagementSimulator` L766
- def `_current_timestamp` L714
- def `_split_into_segments` L719
- def `_preview_text` L733
- def `_count_keyword_hits` L741
- def `_estimate_severity` L749
- def `_random_variation` L757
- def `get_reader_engagement_simulator` L3464
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- chapter_writing_planner
- quality_inspector

## 它依赖的 core 模块
- event_bus
- paths
- safe_exceptions
- text_utils

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
