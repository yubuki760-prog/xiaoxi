# 模块卡 · core/stock_source_helpers

> 源: `core/stock_source_helpers.py` · 116 行 · 卡生成于 mtime 1797333051
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- def `_to_float` L8
- def `_market_codes` L25
- def `_tx_qq_codes` L51
- def `_tx_prefix_from_field` L56
- def `_tx_snapshot_row` L68
- def `_or_num` L113

## 调用方（谁 import 它）
- stock_aggregation_validation_mixin
- stock_baostock_backend
- stock_eastmoney_backend
- stock_multi_source
- stock_netease_backend
- stock_prediction_detail_mixin
- stock_review_operations_mixin
- stock_sina_backend
- stock_source_parsers
- stock_tencent_backend

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_stock_netease_input_contract.py
- tests/test_stock_ticker_code_mapping.py
