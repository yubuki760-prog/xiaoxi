# 模块卡 · core/stock_data_bus

> 源: `core/stock_data_bus.py` · 2226 行 · 卡生成于 mtime 1797320523
> 职责: 股票数据总线（Stock Data Bus）——V7.14。

## 入口符号（行号定位用，禁止整读源码）
- class `StockDataType` L63
- class `DataQualityLevel` L100
- class `DataFlowDirection` L125
- class `DataQualityScore` L148
- class `DataFlowTrace` L208
- class `StockDataPacket` L268
- class `DataSubscription` L459
- class `ReplayRecord` L534
- class `DataDeliveryResult` L584
- class `BusStatistics` L610
- class `StockDataBus` L654
- def `_parse_iso_datetime` L255
- def `get_stock_data_bus` L2005
- def `reset_stock_data_bus` L2039
- def `publish_market_data` L2054
- def `publish_news` L2087
- def `publish_technical_indicator` L2122
- def `publish_prediction` L2155
- def `publish_alert` L2194
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- stock_alert_system
- stock_backtest_engine
- stock_capital_flow_analyzer
- stock_news_analysis_mixin
- stock_news_learning
- stock_prediction_learning
- stock_sector_rotation_analyzer

## 它依赖的 core 模块
- callback_utils
- enhanced_event_bus
- paths

## 读取的配置键
- （无）

## 相关测试
- tests/test_stock_data_bus_factory_contract.py
- tests/test_stock_data_bus_time_contract.py
