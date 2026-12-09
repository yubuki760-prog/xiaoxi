# 模块卡 · core/reasoning_engine

> 源: `core/reasoning_engine.py` · 1143 行 · 卡生成于 mtime 1796627301
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `ReasoningEngine` L110
- def `extract_setting_facts` L31
- def `_extract_facts_from_cards` L52
- def `_format_setting_card_fact` L62
- def `detect_worldview_cross_conflict` L73

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- outline_constraint_mixin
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
- prose_preference_policy
- safe_exceptions
- super_guardian

## 读取的配置键
- （无）

## 相关测试
- tests/test_c1_atomic_write_json_dry.py
- tests/test_demand_route_fidelity.py
- tests/test_health_check_fix_plan_wiring.py
- tests/test_prose_preference_policy.py
- tests/test_reasoning_health_fix_plan.py
