# 模块卡 · core/stock_technical_indicators

> 源: `core/stock_technical_indicators.py` · 1567 行 · 卡生成于 mtime 1797494638
> 职责: 筱溪股票技术指标公式库。

## 入口符号（行号定位用，禁止整读源码）
- class `TechnicalIndicatorEngine` L13
- def `_gas_macd` L920
- def `_gas_kdj` L935
- def `_gas_boll` L950
- def `_gas_rsi` L965
- def `_gas_ma` L982
- def `_gas_ema` L998
- def `_gas_atr` L1008
- def `_gas_obv` L1021
- def `_gas_wr` L1030
- def `_gas_cci` L1044
- def `_gas_dmi` L1064
- def `_gas_sar` L1081
- def `_gas_trix` L1092
- def `_gas_vr` L1108
- def `_gas_emv` L1122
- …（截断，全量见源码；定位用 code_explore find-def）

## 调用方（谁 import 它）
- stock_analysis_gui
- stock_multi_timeframe_analyzer
- stock_review_operations_mixin
- stock_technical_factors_mixin

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_peripheral_boundaries_contract.py
- tests/test_stock_technical_indicators_isolation.py
