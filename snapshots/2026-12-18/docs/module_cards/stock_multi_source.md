# 模块卡 · core/stock_multi_source

> 源: `core/stock_multi_source.py` · 336 行 · 卡生成于 mtime 1796534688
> 职责: stock_multi_source.py - 多数据源聚合器

## 入口符号（行号定位用，禁止整读源码）
- class `MultiSourceAggregator` L179

## 调用方（谁 import 它）
- stock_analysis_gui
- stock_market_enrichment_mixin
- stock_market_fetch_support_mixin

## 它依赖的 core 模块
- stock_aggregation_fetch_mixin
- stock_aggregation_validation_mixin
- stock_akshare_backend
- stock_baostock_backend
- stock_eastmoney_backend
- stock_netease_backend
- stock_sina_backend
- stock_source_helpers
- stock_source_parsers
- stock_tencent_backend

## 读取的配置键
- （无）

## 相关测试
- tests/test_r4_char_stock_multi_source.py
- tests/test_stock_launcher_resilience.py
- tests/test_stock_snapshot_fltt2.py
