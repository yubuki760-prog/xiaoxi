# 模块卡 · core/stock_anomaly_detector

> 源: `core/stock_anomaly_detector.py` · 2210 行 · 卡生成于 mtime 1797492379
> 职责: 股票异常检测与自修复引擎 (Stock Anomaly Detection & Self-Healing Engine)

## 入口符号（行号定位用，禁止整读源码）
- class `AnomalyType` L101
- class `AnomalySeverity` L118
- class `AnomalyReport` L128
- class `RepairAttempt` L172
- class `AnomalyHistoryEntry` L203
- class `AnomalyStats` L237
- class `RepairStrategy` L381
- class `DataFallbackRepair` L399
- class `DataInterpolationRepair` L447
- class `IndicatorRecalculateRepair` L524
- class `IndicatorMarkUntrustedRepair` L569
- class `PredictionLowerConfidenceRepair` L600
- class `PredictionTriggerManualReviewRepair` L641
- class `LearningRollbackWeightsRepair` L672
- class `LearningResetStateRepair` L710
- def `_build_stock_logger` L36
- def `_safe_json_load` L263
- def `_safe_json_save` L288
- def `_calculate_zscore` L314
- def `_normalize_score` L332
- def `_score_to_severity` L349
- def `_generate_anomaly_id` L369
- def `_generate_attempt_id` L373
- def `get_stock_anomaly_detector` L2160
- def `quick_detect_and_repair` L2180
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
- event_bus
- paths
- safe_utils
- singleton_mixin
- stock_data_quality_support

## 读取的配置键
- （无）

## 相关测试
- tests/test_ai_self_upgrade_phantom_getters.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_doubao_stock_anomaly_history_phantom.py
- tests/test_stock_anomaly_repair_contract.py
