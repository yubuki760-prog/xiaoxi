# 模块卡 · core/stock_source_parsers

> 源: `core/stock_source_parsers.py` · 321 行 · 卡生成于 mtime 1796534570
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- def `_ticker_to_ak_code` L10
- def `_ticker_to_ts_code` L16
- def `_ticker_to_eastmoney_secid` L21
- def `eastmoney_ticker` L32
- def `_em_snapshot_row` L46
- def `_em_kline_row` L84
- def `_em_f10_code` L103
- def `_em_news_rows` L116
- def `_em_news_item` L123
- def `_ak_spot_columns` L141
- def `_ak_match_ticker` L148
- def `_ak_snapshot_row` L157
- def `_ak_kline_row` L188
- def `_ak_news_columns` L204
- def `_ak_news_item` L213
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- stock_aggregation_validation_mixin
- stock_akshare_backend
- stock_eastmoney_backend
- stock_multi_source
- stock_tushare_backend

## 它依赖的 core 模块
- stock_source_helpers

## 读取的配置键
- （无）

## 相关测试
- （无，新增功能须补）
