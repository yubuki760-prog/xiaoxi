# 模块卡 · core/stock_anomaly_detector

> 源: `core/stock_anomaly_detector.py` · 2253 行 · 卡生成于 mtime 1796041995
> 职责: 股票异常检测与自修复引擎 (Stock Anomaly Detection & Self-Healing Engine)

## 入口符号（行号定位用，禁止整读源码）
- class `AnomalyType` L102
- class `AnomalySeverity` L120
- class `AnomalyReport` L131
- class `RepairAttempt` L176
- class `AnomalyHistoryEntry` L208
- class `AnomalyStats` L243
- class `RepairStrategy` L395
- class `DataFallbackRepair` L414
- class `DataInterpolationRepair` L463
- class `IndicatorRecalculateRepair` L536
- class `IndicatorMarkUntrustedRepair` L582
- class `PredictionLowerConfidenceRepair` L614
- class `PredictionTriggerManualReviewRepair` L656
- class `LearningRollbackWeightsRepair` L688
- class `LearningResetStateRepair` L727
- def `_build_stock_logger` L34
- def `_safe_json_load` L270
- def `_safe_json_save` L296
- def `_calculate_zscore` L323
- def `_normalize_score` L342
- def `_score_to_severity` L360
- def `_generate_anomaly_id` L381
- def `_generate_attempt_id` L386
- def `get_stock_anomaly_detector` L2202
- def `quick_detect_and_repair` L2223
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- stock_alert_system
- stock_backtest_engine
- stock_capital_flow_analyzer
- stock_news_learning
- stock_prediction_learning

## 它依赖的 core 模块
- paths
- safe_utils
- singleton_mixin
- universal_self_healing_manager

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_self_upgrade_phantom_getters.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_doubao_stock_anomaly_history_phantom.py
