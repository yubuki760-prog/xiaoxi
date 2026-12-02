# 模块卡 · core/reasoning_engine

> 源: `core/reasoning_engine.py` · 992 行 · 卡生成于 mtime 1796042544
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ReasoningEngine` L98
- def `extract_setting_facts` L31
- def `detect_worldview_cross_conflict` L61

## 调用方（谁 import 它）
- ai_controller
- outline_manager
- thought_engine
- world_state_manager

## 它依赖的 core 模块
- atomic_write
- config
- creative_autonomy_charter
- dynamic_worldview_engine
- fallback_trace
- log_compat
- narrative_contract
- safe_exceptions
- super_guardian

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_health_check_fix_plan_wiring.py
- tests/test_reasoning_health_fix_plan.py
