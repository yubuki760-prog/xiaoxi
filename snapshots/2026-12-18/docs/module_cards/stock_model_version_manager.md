# 模块卡 · core/stock_model_version_manager

> 源: `core/stock_model_version_manager.py` · 1839 行 · 卡生成于 mtime 1797315540
> 职责: 股票模型版本管理器 (Stock Model Version Manager)。

## 入口符号（行号定位用，禁止整读源码）
- class `VersionStatus` L66
- class `GrayscalePhase` L75
- class `ModelVersionMetadata` L88
- class `PerformanceRecord` L146
- class `GrayscaleState` L201
- class `VersionComparisonResult` L244
- class `StockModelVersionManager` L282
- def `get_stock_model_version_manager` L1816
- def `reset_stock_model_version_manager` L1835

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- stock_prediction_learning

## 它依赖的 core 模块
- stock_learning_model_store
- stock_model_performance_validation

## 读取的配置键
- （无）

## 相关测试
- tests/test_chapter_receipt_import_contract.py
- tests/test_p1_ghost_imports.py
- tests/test_stock_backtest_weight_restore.py
- tests/test_stock_model_performance_contract.py
