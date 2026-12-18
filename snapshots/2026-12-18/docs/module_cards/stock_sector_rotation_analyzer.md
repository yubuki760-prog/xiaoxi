# 模块卡 · core/stock_sector_rotation_analyzer

> 源: `core/stock_sector_rotation_analyzer.py` · 2636 行 · 卡生成于 mtime 1797321479
> 职责: A股板块轮动分析器（Stock Sector Rotation Analyzer）。

## 入口符号（行号定位用，禁止整读源码）
- class `SectorCategory` L44
- class `RotationPhase` L71
- class `SectorStrengthLevel` L92
- class `SectorStockData` L178
- class `SectorStrength` L236
- class `CapitalFlow` L308
- class `RotationSignal` L359
- class `SectorRotationCycle` L406
- class `SectorResonance` L443
- class `LeadingStock` L480
- class `SectorAllocationAdvice` L523
- class `SectorRotationReport` L583
- class `StockSectorRotationAnalyzer` L642
- def `get_sector_rotation_analyzer` L2602
- def `reset_sector_rotation_analyzer` L2627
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
- tests/test_sector_resonance_contract.py
