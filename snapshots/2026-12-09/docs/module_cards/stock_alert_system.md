# 模块卡 · core/stock_alert_system

> 源: `core/stock_alert_system.py` · 2711 行 · 卡生成于 mtime 1796540509
> 职责: 股票实时预警系统（Stock Alert System）——V7.14。

## 入口符号（行号定位用，禁止整读源码）
- class `AlertLevel` L139
- class `AlertType` L166
- class `TriggerType` L239
- class `AlertStatus` L260
- class `AlertRule` L285
- class `AlertRecord` L383
- class `AlertStats` L472
- class `SuppressionRule` L499
- class `AlertNotifier` L571
- class `LogNotifier` L591
- class `CallbackNotifier` L623
- class `DataBusNotifier` L653
- class `StockAlertSystem` L726
- def `_level_to_log_level` L702
- def `get_stock_alert_system` L2625
- def `reset_stock_alert_system` L2641
- def `quick_alert` L2658
- def `alert_from_anomaly` L2701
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
- tests/test_architecture_contract.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_peripheral_boundaries_contract.py
