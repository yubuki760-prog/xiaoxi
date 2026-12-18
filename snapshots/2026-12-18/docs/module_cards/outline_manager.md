# 模块卡 · core/outline_manager

> 源: `core/outline_manager.py` · 955 行 · 卡生成于 mtime 1797494754
> 职责: （无 docstring，待补）

## 入口符号（行号定位用，禁止整读源码）
- class `InvalidIdentifierError` L76
- class `OutlineManager` L79

## 调用方（谁 import 它）
- ai_controller_component_init_mixin
- ai_controller_patch
- outline_generation_flow_support
- outline_readiness_gate
- tests.test_round5_regressions

## 它依赖的 core 模块
- authoritative_path_engine
- config
- event_emit_mixin
- log_compat
- outline_backup_mixin
- outline_capacity_mixin
- outline_confirmation_mixin
- outline_constraint_mixin
- outline_generation_orchestration_mixin
- outline_integrity_mixin

## 读取的配置键
- `CHAPTERS_PER_VOLUME`
- `VOLUME_ONLY_OUTLINE`

## 相关测试
- tests/test_ai_controller_arc_routing.py
- tests/test_architecture_characterization.py
- tests/test_architecture_contract.py
- tests/test_arc_range_guard.py
- tests/test_base_enhancer_fallback_resilience.py
