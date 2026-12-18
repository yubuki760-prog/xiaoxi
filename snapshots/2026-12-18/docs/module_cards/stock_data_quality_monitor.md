# 模块卡 · core/stock_data_quality_monitor

> 源: `core/stock_data_quality_monitor.py` · 2023 行 · 卡生成于 mtime 1797494239
> 职责: 股票数据质量监控器。

## 入口符号（行号定位用，禁止整读源码）
- class `DataQualityLevel` L91
- class `DataSourceStatus` L99
- class `DegradationAction` L106
- class `AnomalyType` L113
- class `StockBarData` L131
- class `QualityAnomaly` L185
- class `DataSourceHealth` L221
- class `DimensionScore` L263
- class `QualitySnapshot` L293
- class `DegradationRecord` L335
- class `QualityReport` L371
- class `BaseDetector` L474
- class `MissingFieldDetector` L503
- class `PriceAnomalyDetector` L552
- class `TimeDelayDetector` L655
- def `get_stock_data_quality_monitor` L1911
- def `_register_with_project_file_classifier` L1952
- def `quick_scan` L1990
- def `get_current_quality_score` L2004
- def `generate_quality_report` L2013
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
- stock_data_quality_support
- stock_quality_scan_support

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_extended_import_cycles.py
- tests/test_stock_data_bus_factory_contract.py
- tests/test_stock_data_quality_empty.py
