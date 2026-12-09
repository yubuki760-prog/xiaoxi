# 模块卡 · core/code_executor

> 源: `core/code_executor.py` · 167 行 · 卡生成于 mtime 1796324380
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `CodeExecutor` L68
- def `fix_ai_generated_code` L12
- def `prepare_execution` L45
- def `run_sandboxed_code` L56

## 调用方（谁 import 它）
- action_executor
- ai_controller
- ai_controller_component_init_mixin
- knowledge_manager
- self_learning_steps_mixin

## 它依赖的 core 模块
- log_compat
- logger
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_p03_exec_guard.py
- tests/test_peripheral_boundaries_contract.py
