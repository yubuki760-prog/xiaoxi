# 模块卡 · core/logger

> 源: `core/logger.py` · 343 行 · 卡生成于 mtime 1797340333
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ActionLogger` L13
- class `ProjectLogger` L201
- def `get_logger` L315

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- code_executor
- experience_distiller
- macro_recorder

## 它依赖的 core 模块
- config
- log_bridge
- log_compat
- safe_exceptions

## 读取的配置键
- （无）

## 相关测试
- tests/test_log_bridge_buffer.py
- tests/test_log_export_outcome.py
- tests/test_log_mixin_input_resilience.py
- tests/test_r3_callable_fallback_fixes.py
- tests/test_unified_logger_resilience.py
