# 模块卡 · core/stock_capital_flow_analyzer

> 源: `core/stock_capital_flow_analyzer.py` · 2299 行 · 卡生成于 mtime 1796046893
> 职责: 股票资金流向分析器 (Stock Capital Flow Analyzer) —— V7.14

## 入口符号（行号定位用，禁止整读源码）
- class `OrderType` L95
- class `CapitalFlowDirection` L107
- class `CapitalFlowTrend` L115
- class `DivergenceType` L127
- class `OrderFlow` L141
- class `CapitalFlowSnapshot` L185
- class `SectorCapitalFlow` L299
- class `ConcentrationAnalysis` L358
- class `SustainabilityAnalysis` L387
- class `DivergenceSignal` L420
- class `CapitalFlowStats` L461
- class `StockCapitalFlowAnalyzer` L650
- def `_classify_order_type` L501
- def `_calculate_flow_direction` L519
- def `_calculate_weighted_flow` L561
- def `_linear_regression_slope` L602
- def `_calculate_herfindahl_index` L627
- def `get_capital_flow_analyzer` L2197
- def `get_stock_capital_flow_analyzer` L2213
- def `quick_analyze_stock_flow` L2225
- def `quick_detect_divergence` L2266
- def `quick_analyze_sector` L2283
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- stock_news_learning

## 它依赖的 core 模块
- paths
- singleton_mixin
- stock_anomaly_detector
- stock_data_bus

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_b2c_migration_sites.py
