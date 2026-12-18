# 模块卡 · core/stock_data_quality_support

> 源: `core/stock_data_quality_support.py` · 139 行 · 卡生成于 mtime 1797494135
> 职责: 行情质量评分与多源补全的输入归一和编排辅助。

## 入口符号（行号定位用，禁止整读源码）
- def `finite_number` L13
- def `klines_numeric_series` L21
- def `invalid_number` L45
- def `missing_quality_fields` L54
- def `ohlc_consistency_issues` L60
- def `finite_ratio` L78
- def `raw_score` L86
- def `factor_map` L95
- def `needs_further_fusion` L99
- def `_fuse_source` L108
- def `fuse_multisource` L124

## 调用方（谁 import 它）
- stock_anomaly_detector
- stock_data_quality_monitor

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
