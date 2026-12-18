# 模块卡 · core/stock_launcher

> 源: `core/stock_launcher.py` · 402 行 · 卡生成于 mtime 1797408596
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `StockLauncherConfig` L58
- class `PreflightResult` L113
- class `StartupProgressBridge` L207
- class `StockAppContext` L266
- def `_check_python_version` L123
- def `_check_tkinter` L131
- def `_check_network` L140
- def `_check_data_sources` L155
- def `_check_reports_dir` L165
- def `run_preflight` L174
- def `_print_preflight` L313
- def `main` L326

## 调用方（谁 import 它）
- （无）

## 它依赖的 core 模块
- safe_utils
- stock_analysis_gui

## 读取的配置键
- （无）

## 相关测试
- tests/test_peripheral_boundaries_contract.py
- tests/test_stock_launcher_resilience.py
