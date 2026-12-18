# 模块卡 · core/log_mixin

> 源: `core/log_mixin.py` · 571 行 · 卡生成于 mtime 1797433315
> 职责: 日志子系统 V2 —— 统一 _log Mixin、高级日志管理与结构化输出。

## 入口符号（行号定位用，禁止整读源码）
- class `LogLevel` L77
- class `LogMixin` L108
- class `_LogMixinBase` L193
- class `Logger` L206
- class `LogContext` L347
- class `BatchLogBuffer` L385
- class `LogAggregator` L516
- def `_load_global_flags` L56
- def `timed_log` L470

## 调用方（谁 import 它）
- ai_controller
- lore_revelation_manager
- outline_detail_filler
- plugin_auto_fix_engine

## 它依赖的 core 模块
- log_compat
- log_mixin_support

## 读取的配置键
- （无）

## 相关测试
- tests/test_log_mixin_input_resilience.py
