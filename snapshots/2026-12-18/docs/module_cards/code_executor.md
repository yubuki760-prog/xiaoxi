# 模块卡 · core/code_executor

> 源: `core/code_executor.py` · 155 行 · 卡生成于 mtime 1797167881
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `CodeExecutor` L117
- def `_compiles` L15
- def `_split_inline_suite` L23
- def `_branch_indent` L30
- def `_repair_block_indent` L53
- def `fix_ai_generated_code` L78
- def `prepare_execution` L94
- def `run_sandboxed_code` L105

## 调用方（谁 import 它）
- action_executor
- ai_controller
- ai_controller_component_init_mixin
- knowledge_manager
- self_learning_steps_mixin

## 它依赖的 core 模块
- code_execution_sandbox
- log_compat
- logger
- safe_exceptions
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_code_executor_indent_repair.py
- tests/test_p03_exec_guard.py
- tests/test_peripheral_boundaries_contract.py
- tests/test_self_learning_step_honesty.py
