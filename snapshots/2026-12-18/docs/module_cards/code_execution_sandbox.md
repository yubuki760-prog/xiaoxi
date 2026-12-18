# 模块卡 · core/code_execution_sandbox

> 源: `core/code_execution_sandbox.py` · 122 行 · 卡生成于 mtime 1797142304
> 职责: 受控动态执行的模块代理、内置裁剪与路径边界。

## 入口符号（行号定位用，禁止整读源码）
- class `_SafeOS` L37
- def `_within_roots` L12
- def `build_safe_open` L22
- def `_safe_os_proxy` L85
- def `_safe_builtins` L89
- def `build_exec_env` L99
- def `default_sandbox_dir` L121

## 调用方（谁 import 它）
- code_executor

## 它依赖的 core 模块
- （无）

## 读取的配置键
- （无）

## 相关测试
- tests/test_p03_exec_guard.py
