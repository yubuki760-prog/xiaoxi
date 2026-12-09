# 模块卡 · core/stock_capital_flow_analyzer

> 源: `core/stock_capital_flow_analyzer.py` · 2298 行 · 卡生成于 mtime 1796047548
> 职责: 股票资金流向分析器 (Stock Capital Flow Analyzer) —— V7.14

## 入口符号（行号定位用，禁止整读源码）
- class `OrderType` L94
- class `CapitalFlowDirection` L106
- class `CapitalFlowTrend` L114
- class `DivergenceType` L126
- class `OrderFlow` L140
- class `CapitalFlowSnapshot` L184
- class `SectorCapitalFlow` L298
- class `ConcentrationAnalysis` L357
- class `SustainabilityAnalysis` L386
- class `DivergenceSignal` L419
- class `CapitalFlowStats` L460
- class `StockCapitalFlowAnalyzer` L649
- def `_classify_order_type` L500
- def `_calculate_flow_direction` L518
- def `_calculate_weighted_flow` L560
- def `_linear_regression_slope` L601
- def `_calculate_herfindahl_index` L626
- def `get_capital_flow_analyzer` L2196
- def `get_stock_capital_flow_analyzer` L2212
- def `quick_analyze_stock_flow` L2224
- def `quick_detect_divergence` L2265
- def `quick_analyze_sector` L2282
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
