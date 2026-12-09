# 模块卡 · core/stock_prediction_learning

> 源: `core/stock_prediction_learning.py` · 703 行 · 卡生成于 mtime 1796573119
> 职责: 筱溪股票趋势预测学习闭环。

## 入口符号（行号定位用，禁止整读源码）
- class `StockPredictionLearningTracker` L50
- def `_or_zero` L41
- def `_adjust_clamped_score` L45
- def `get_stock_prediction_learning_tracker` L635
- def `predict_with_confidence` L646
- def `backtest_strategy` L666

## 调用方（谁 import 它）
- idle_learning_engine
- stock_model_version_manager
- stock_news_learning

## 它依赖的 core 模块
- stock_anomaly_detector
- stock_backtest_engine
- stock_data_bus
- stock_data_quality_monitor
- stock_model_version_manager
- stock_prediction_confidence_engine

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
