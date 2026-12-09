# 模块卡 · core/stock_data_bus

> 源: `core/stock_data_bus.py` · 2228 行 · 卡生成于 mtime 1796042539
> 职责: 股票数据总线（Stock Data Bus）——V7.14。

## 入口符号（行号定位用，禁止整读源码）
- class `StockDataType` L64
- class `DataQualityLevel` L103
- class `DataFlowDirection` L130
- class `DataQualityScore` L155
- class `DataFlowTrace` L216
- class `StockDataPacket` L265
- class `DataSubscription` L456
- class `ReplayRecord` L533
- class `DataDeliveryResult` L585
- class `BusStatistics` L613
- class `StockDataBus` L659
- def `get_stock_data_bus` L2001
- def `reset_stock_data_bus` L2036
- def `publish_market_data` L2052
- def `publish_news` L2086
- def `publish_technical_indicator` L2122
- def `publish_prediction` L2156
- def `publish_alert` L2196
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
