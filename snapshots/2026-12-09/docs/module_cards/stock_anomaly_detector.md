# 模块卡 · core/stock_anomaly_detector

> 源: `core/stock_anomaly_detector.py` · 2254 行 · 卡生成于 mtime 1796047528
> 职责: 股票异常检测与自修复引擎 (Stock Anomaly Detection & Self-Healing Engine)

## 入口符号（行号定位用，禁止整读源码）
- class `AnomalyType` L103
- class `AnomalySeverity` L121
- class `AnomalyReport` L132
- class `RepairAttempt` L177
- class `AnomalyHistoryEntry` L209
- class `AnomalyStats` L244
- class `RepairStrategy` L396
- class `DataFallbackRepair` L415
- class `DataInterpolationRepair` L464
- class `IndicatorRecalculateRepair` L537
- class `IndicatorMarkUntrustedRepair` L583
- class `PredictionLowerConfidenceRepair` L615
- class `PredictionTriggerManualReviewRepair` L657
- class `LearningRollbackWeightsRepair` L689
- class `LearningResetStateRepair` L728
- def `_build_stock_logger` L35
- def `_safe_json_load` L271
- def `_safe_json_save` L297
- def `_calculate_zscore` L324
- def `_normalize_score` L343
- def `_score_to_severity` L361
- def `_generate_anomaly_id` L382
- def `_generate_attempt_id` L387
- def `get_stock_anomaly_detector` L2203
- def `quick_detect_and_repair` L2224
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- stock_alert_system
- stock_all_a_rank_detail_mixin
- stock_all_a_scan_mixin
- stock_backtest_engine
- stock_capital_flow_analyzer
- stock_news_analysis_mixin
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
