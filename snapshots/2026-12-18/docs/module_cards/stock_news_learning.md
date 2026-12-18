# 模块卡 · core/stock_news_learning

> 源: `core/stock_news_learning.py` · 1535 行 · 卡生成于 mtime 1796834224
> 职责: 新闻到股票影响汇总学习执行器。

## 入口符号（行号定位用，禁止整读源码）
- class `StockNewsLearningSession` L44
- def `scan_with_quality_check` L1481

## 调用方（谁 import 它）
- gui_quick_actions
- idle_learning_engine
- stock_analysis_gui

## 它依赖的 core 模块
- learned_knowledge_store
- paths
- public_market_fetcher
- safe_utils
- stock_alert_system
- stock_all_a_rank_detail_mixin
- stock_all_a_scan_mixin
- stock_capital_flow_analyzer
- stock_data_bus
- stock_data_quality_mixin

## 读取的配置键
- （无）

## 相关测试
- tests/test_architecture_contract.py
- tests/test_extended_import_cycles.py
- tests/test_hardware_orchestrator_legacy.py
- tests/test_peripheral_boundaries_contract.py
- tests/test_r3_callable_fallback_fixes.py
