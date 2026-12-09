# 模块卡 · core/stock_backtest_engine

> 源: `core/stock_backtest_engine.py` · 2111 行 · 卡生成于 mtime 1796574458
> 职责: 股票策略回测引擎 (Stock Backtest Engine)

## 入口符号（行号定位用，禁止整读源码）
- class `TradeDirection` L124
- class `SignalType` L132
- class `BacktestStatus` L141
- class `KLineData` L155
- class `TradeRecord` L215
- class `DailyPortfolio` L268
- class `SignalEvent` L300
- class `BacktestResult` L325
- class `StrategyBase` L408
- class `MovingAverageCrossStrategy` L476
- class `RSIStrategy` L559
- class `MACDStrategy` L659
- class `StockBacktestEngine` L756
- def `_bt_safe_float` L61
- def `_mean` L71
- def `_std` L78
- def `_percentile` L87
- def `_rb_find_kline` L1633
- def `_rb_load_ticker_data` L1638
- def `_rb_generate_day_signals` L1655
- def `_rb_process_sell_signals` L1679
- def `_rb_check_stop_take` L1733
- def `_rb_process_buy_signals` L1786
- def `_rb_record_daily_nav` L1839
- def `_rb_force_close_all` L1870
- def `get_stock_backtest_engine` L1921
- def `reset_stock_backtest_engine` L1968
- def `_cp_series` L1984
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
