# 模块卡 · core/stock_multi_timeframe_analyzer

> 源: `core/stock_multi_timeframe_analyzer.py` · 1788 行 · 卡生成于 mtime 1797314229
> 职责: 股票多时间框架分析器。

## 入口符号（行号定位用，禁止整读源码）
- class `TimeFrame` L24
- class `TrendDirection` L62
- class `TimeFrameRecommendation` L93
- class `SingleTimeFrameAnalysis` L128
- class `TimeFrameConsistency` L189
- class `MultiTimeFrameScore` L255
- class `TimeFrameSwitchAdvice` L302
- class `MultiTimeFrameAnalysisResult` L347
- class `StockMultiTimeframeAnalyzer` L397
- def `get_stock_multi_timeframe_analyzer` L1763

## 调用方（谁 import 它）
- ai_self_upgrade_engine
- stock_news_analysis_mixin

## 它依赖的 core 模块
- singleton_mixin
- stock_technical_indicators

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0203_init_defaults.py
- tests/test_c1_b2c_migration_sites.py
- tests/test_doubao_stock_timeframe_cache_phantom.py
- tests/test_stock_timeframe_consistency.py
