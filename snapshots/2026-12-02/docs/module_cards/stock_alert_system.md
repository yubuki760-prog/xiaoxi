# 模块卡 · core/stock_alert_system

> 源: `core/stock_alert_system.py` · 2694 行 · 卡生成于 mtime 1796042014
> 职责: 股票实时预警系统（Stock Alert System）——V7.14。

## 入口符号（行号定位用，禁止整读源码）
- class `AlertLevel` L133
- class `AlertType` L160
- class `TriggerType` L233
- class `AlertStatus` L254
- class `AlertRule` L279
- class `AlertRecord` L377
- class `AlertStats` L466
- class `SuppressionRule` L493
- class `AlertNotifier` L565
- class `LogNotifier` L585
- class `CallbackNotifier` L617
- class `DataBusNotifier` L647
- class `StockAlertSystem` L720
- def `_level_to_log_level` L696
- def `get_stock_alert_system` L2608
- def `reset_stock_alert_system` L2624
- def `quick_alert` L2641
- def `alert_from_anomaly` L2684
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- stock_news_learning

## 它依赖的 core 模块
- paths
- singleton_mixin
- stock_anomaly_detector
- stock_data_bus
- stock_prediction_confidence_engine

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_b2c_migration_sites.py
