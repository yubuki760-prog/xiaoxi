# 模块卡 · core/engine_initializer

> 源: `core/engine_initializer.py` · 452 行 · 卡生成于 mtime 1797399410
> 职责: V8.0 引擎初始化管理器——AI 自升级引擎的统一初始化路径。

## 入口符号（行号定位用，禁止整读源码）
- class `AssemblyPhase` L41
- class `StartupStep` L53
- class `StartupAssembly` L68
- class `EngineSpec` L196
- class `EngineInitializer` L249
- def `get_engine_initializer` L433
- def `create_default_engine_specs` L444

## 调用方（谁 import 它）
- ai_controller
- ai_controller_startup_lifecycle
- ai_self_upgrade_engine

## 它依赖的 core 模块
- log_compat
- safe_utils

## 读取的配置键
- （无）

## 相关测试
- tests/test_doubao_audit_log_phantom.py
- tests/test_doubao_engine_initializer_phantom.py
- tests/test_engine_initializer_lifecycle.py
- tests/test_extended_import_cycles.py
- tests/test_p1b_ab_string_refs.py
