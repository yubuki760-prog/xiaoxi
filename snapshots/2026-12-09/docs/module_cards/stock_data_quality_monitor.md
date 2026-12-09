# 模块卡 · core/stock_data_quality_monitor

> 源: `core/stock_data_quality_monitor.py` · 2080 行 · 卡生成于 mtime 1792396503
> 职责: 股票数据质量监控器。

## 入口符号（行号定位用，禁止整读源码）
- class `DataQualityLevel` L86
- class `DataSourceStatus` L95
- class `DegradationAction` L103
- class `AnomalyType` L111
- class `StockBarData` L130
- class `QualityAnomaly` L185
- class `DataSourceHealth` L222
- class `DimensionScore` L265
- class `QualitySnapshot` L296
- class `DegradationRecord` L339
- class `QualityReport` L376
- class `BaseDetector` L480
- class `MissingFieldDetector` L510
- class `PriceAnomalyDetector` L570
- class `TimeDelayDetector` L659
- def `get_stock_data_quality_monitor` L1963
- def `_register_with_project_file_classifier` L2005
- def `quick_scan` L2045
- def `get_current_quality_score` L2060
- def `generate_quality_report` L2070
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- stock_all_a_rank_detail_mixin
- stock_all_a_scan_mixin
- stock_news_learning
- stock_prediction_learning

## 它依赖的 core 模块
- fallback_trace
- singleton_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_stock_data_bus_factory_contract.py
