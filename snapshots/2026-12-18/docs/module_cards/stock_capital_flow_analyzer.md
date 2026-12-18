# 模块卡 · core/stock_capital_flow_analyzer

> 源: `core/stock_capital_flow_analyzer.py` · 2278 行 · 卡生成于 mtime 1797319257
> 职责: 股票资金流向分析器 (Stock Capital Flow Analyzer) —— V7.14

## 入口符号（行号定位用，禁止整读源码）
- class `OrderType` L93
- class `CapitalFlowDirection` L104
- class `CapitalFlowTrend` L111
- class `DivergenceType` L122
- class `OrderFlow` L135
- class `CapitalFlowSnapshot` L178
- class `SectorCapitalFlow` L292
- class `ConcentrationAnalysis` L350
- class `SustainabilityAnalysis` L378
- class `DivergenceSignal` L410
- class `CapitalFlowStats` L450
- class `StockCapitalFlowAnalyzer` L633
- def `_classify_order_type` L489
- def `_calculate_flow_direction` L506
- def `_calculate_weighted_flow` L547
- def `_linear_regression_slope` L587
- def `_calculate_herfindahl_index` L611
- def `get_capital_flow_analyzer` L2180
- def `get_stock_capital_flow_analyzer` L2195
- def `quick_analyze_stock_flow` L2206
- def `quick_detect_divergence` L2246
- def `quick_analyze_sector` L2262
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
- tests/test_capital_flow_conservation.py
