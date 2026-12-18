# 模块卡 · core/action_executor

> 源: `core/action_executor.py` · 528 行 · 卡生成于 mtime 1797341648
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ActionExecutor` L20
- def `create_file_with_metadata` L519

## 调用方（谁 import 它）
- ai_controller

## 它依赖的 core 模块
- code_executor
- config
- fallback_trace
- learning_context_port
- log_compat
- safe_exceptions
- safe_utils
- task_definition

## 读取的配置键
- （无）

## 相关测试
- tests/test_action_executor_path_safety.py
- tests/test_p03_exec_guard.py
- tests/test_peripheral_boundaries_contract.py
- tests/test_task_executor_input_resilience.py
