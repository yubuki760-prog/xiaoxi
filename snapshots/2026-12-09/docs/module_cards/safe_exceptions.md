# 模块卡 · core/safe_exceptions

> 源: `core/safe_exceptions.py` · 256 行 · 卡生成于 mtime 1796107319
> 职责: 非致命异常记录工具 (V8.0 增强版)

## 入口符号（行号定位用，禁止整读源码）
- def `log_suppressed_exception` L89
- def `log_exception_info` L158
- def `log_exception_warn` L164
- def `safe_execute` L174
- def `safe_call` L222

## 调用方（谁 import 它）
- action_executor
- ai_controller
- ai_controller_chapter_support
- ai_controller_chat_error_support
- ai_controller_chat_support
- ai_controller_component_init_mixin
- ai_controller_creation_helpers
- ai_controller_demand_actions_mixin
- ai_controller_demand_support
- ai_controller_helpers
- …共 144 个

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_a8_e0601_guards.py
- tests/test_memory_chain_repair.py
- tests/test_r3_callable_fallback_fixes.py
