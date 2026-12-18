# 模块卡 · core/stock_quality_scan_support

> 源: `core/stock_quality_scan_support.py` · 77 行 · 卡生成于 mtime 1797331687
> 职责: 股票质量扫描的无状态汇总与降级源选择。

## 入口符号（行号定位用，禁止整读源码）
- def `scan_dimensions` L9
- def `empty_scan_anomaly` L30
- def `record_scan_state` L39
- def `choose_fallback_source` L61

## 调用方（谁 import 它）
- stock_data_quality_monitor

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_extended_import_cycles.py
