# 模块卡 · core/stock_backtest_engine

> 源: `core/stock_backtest_engine.py` · 2059 行 · 卡生成于 mtime 1792396489
> 职责: 股票策略回测引擎 (Stock Backtest Engine)

## 入口符号（行号定位用，禁止整读源码）
- class `TradeDirection` L110
- class `SignalType` L118
- class `BacktestStatus` L127
- class `KLineData` L141
- class `TradeRecord` L201
- class `DailyPortfolio` L254
- class `SignalEvent` L286
- class `BacktestResult` L311
- class `StrategyBase` L394
- class `MovingAverageCrossStrategy` L462
- class `RSIStrategy` L545
- class `MACDStrategy` L645
- class `StockBacktestEngine` L742
- def `_mean` L57
- def `_std` L64
- def `_percentile` L73
- def `_rb_find_kline` L1715
- def `_rb_load_ticker_data` L1720
- def `_rb_generate_day_signals` L1737
- def `_rb_process_sell_signals` L1761
- def `_rb_check_stop_take` L1815
- def `_rb_process_buy_signals` L1868
- def `_rb_record_daily_nav` L1921
- def `_rb_force_close_all` L1952
- def `get_stock_backtest_engine` L2003
- def `reset_stock_backtest_engine` L2050
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- stock_analysis_gui
- stock_prediction_learning

## 它依赖的 core 模块
- singleton_mixin
- stock_anomaly_detector
- stock_data_bus
- stock_prediction_confidence_engine

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_b2c_migration_sites.py
- tests/test_stock_data_bus_factory_contract.py
