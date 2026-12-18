# 模块卡 · core/stock_prediction_learning

> 源: `core/stock_prediction_learning.py` · 692 行 · 卡生成于 mtime 1796983605
> 职责: 筱溪股票趋势预测学习闭环。

## 入口符号（行号定位用，禁止整读源码）
- class `StockPredictionLearningTracker` L54
- def `_or_zero` L45
- def `_adjust_clamped_score` L49
- def `get_stock_prediction_learning_tracker` L624
- def `predict_with_confidence` L635
- def `backtest_strategy` L655

## 调用方（谁 import 它）
- idle_learning_engine
- stock_news_learning

## 它依赖的 core 模块
- stock_anomaly_detector
- stock_backtest_engine
- stock_data_bus
- stock_data_quality_monitor
- stock_learning_model_store
- stock_llm_weight_merge
- stock_model_version_manager
- stock_prediction_confidence_engine

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_receipt_import_contract.py
- tests/test_legacy_llm_learning_engine.py
- tests/test_stock_backtest_weight_restore.py
