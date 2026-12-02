# 模块卡 · core/engine_initializer

> 源: `core/engine_initializer.py` · 205 行 · 卡生成于 mtime 1792233172
> 职责: V8.0 引擎初始化管理器——AI 自升级引擎的统一初始化路径。

## 入口符号（行号定位用，禁止整读源码）
- class `EngineSpec` L40
- class `EngineInitializer` L93
- def `get_engine_initializer` L186
- def `create_default_engine_specs` L197

## 调用方（谁 import 它）
- ai_self_upgrade_engine

## 它依赖的 core 模块
- ai_self_upgrade_engine
- log_compat

## 读取的配置键
- （无）

## 相关测试
- tests/test_doubao_audit_log_phantom.py
- tests/test_doubao_engine_initializer_phantom.py
- tests/test_p1b_ab_string_refs.py
- tests/test_p1c_engine_specs_no_phantom.py
