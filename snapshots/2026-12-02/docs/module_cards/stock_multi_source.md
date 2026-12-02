# 模块卡 · core/stock_multi_source

> 源: `core/stock_multi_source.py` · 2123 行 · 卡生成于 mtime 1796042464
> 职责: stock_multi_source.py - 多数据源聚合器

## 入口符号（行号定位用，禁止整读源码）
- class `EastmoneyHTTPBackend` L109
- class `AkshareBackend` L358
- class `TushareBackend` L529
- class `SinaHTTPBackend` L731
- class `TencentHTTPBackend` L879
- class `NetEaseHTTPBackend` L1076
- class `BaoStockBackend` L1201
- class `MultiSourceAggregator` L1311
- def `_to_float` L54
- def `_ticker_to_ak_code` L69
- def `_ticker_to_ts_code` L75
- def `_ticker_to_eastmoney_secid` L80
- def `eastmoney_ticker` L95

## 调用方（谁 import 它）
- stock_analysis_gui
- stock_news_learning

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
