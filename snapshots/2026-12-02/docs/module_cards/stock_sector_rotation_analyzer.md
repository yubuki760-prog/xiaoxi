# 模块卡 · core/stock_sector_rotation_analyzer

> 源: `core/stock_sector_rotation_analyzer.py` · 2655 行 · 卡生成于 mtime 1792304489
> 职责: A股板块轮动分析器（Stock Sector Rotation Analyzer）。

## 入口符号（行号定位用，禁止整读源码）
- class `SectorCategory` L45
- class `RotationPhase` L73
- class `SectorStrengthLevel` L95
- class `SectorStockData` L184
- class `SectorStrength` L243
- class `CapitalFlow` L316
- class `RotationSignal` L368
- class `SectorRotationCycle` L416
- class `SectorResonance` L454
- class `LeadingStock` L492
- class `SectorAllocationAdvice` L536
- class `SectorRotationReport` L597
- class `StockSectorRotationAnalyzer` L658
- def `get_sector_rotation_analyzer` L2620
- def `reset_sector_rotation_analyzer` L2646
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- stock_news_learning

## 它依赖的 core 模块
- stock_data_bus
- stock_prediction_confidence_engine

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
