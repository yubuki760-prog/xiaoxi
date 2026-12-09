# 模块卡 · core/engine_initializer

> 源: `core/engine_initializer.py` · 453 行 · 卡生成于 mtime 1796463710
> 职责: V8.0 引擎初始化管理器——AI 自升级引擎的统一初始化路径。

## 入口符号（行号定位用，禁止整读源码）
- class `AssemblyPhase` L42
- class `StartupStep` L54
- class `StartupAssembly` L69
- class `EngineSpec` L197
- class `EngineInitializer` L250
- def `get_engine_initializer` L434
- def `create_default_engine_specs` L445

## 调用方（谁 import 它）
- ai_controller
- ai_controller_startup_lifecycle
- ai_self_upgrade_engine

## 它依赖的 core 模块
- ai_self_upgrade_engine
- log_compat

## 读取的配置键
- （无）

## 相关测试
- tests/test_doubao_audit_log_phantom.py
- tests/test_doubao_engine_initializer_phantom.py
- tests/test_engine_initializer_lifecycle.py
- tests/test_p1b_ab_string_refs.py
- tests/test_p1c_engine_specs_no_phantom.py
