# -*- coding: utf-8 -*-
"""P1c-1 守卫：unified_capability_bus 内置能力禁幻影 provider（2026-10-17）。

契约（与 test_p1c_health_monitor_phantom_map 同源）：
- `_register_builtin_capabilities` 的 provider_module 必须全部指向磁盘现实模块；
- 17 幻影名单任一不得以引号字面量回流 unified_capability_bus.py；
- 真实 provider 代表能力不得被误删（防过度删除）。
"""
from pathlib import Path

import pytest

from core import unified_capability_bus as ucb

PHANTOM_MODULES = (  # 17 名单自带副本，参照 test_dynamic_core_protection_category_rules 先例
    "cross_platform_evolution_executor",
    "cross_platform_effect_validator",
    "self_description_system",
    "cross_language_evolution_strategies",
    "cross_platform_dependency_manager",
    "deep_code_repair_engine",
    "evolution_aggression_metrics",
    "enhanced_dependency_tracker",
    "evolution_history_analyzer",
    "capability_fusion_engine",
    "global_operation_risk_manager",
    "universal_self_healing_manager",
    "evolution_capability_propagator",
    "ab_testing_framework",
    "decision_backtrace_analyzer",
    "evolution_pipeline_manager",
    "evolution_permission_manager",
)

# 真实 provider 各族代表能力（磁盘现实模块，禁止误删）
_REAL_ANCHORS = (
    "assess_operation_risk",   # risk_adaptive_engine
    "analyze_failure",         # enhanced_self_healing
    "execute_batch",           # extreme_evolution_executor
    "search_knowledge",        # knowledge_manager
)

_REASON = "core/__init__ 启动防护副作用，与 P1c-1 能力注册断言无关"


def _fresh_builtin_bus() -> ucb.UnifiedCapabilityBus:
    """全新实例 + 仅内置注册（不走 initialize，避开磁盘持久化状态干扰）。"""
    bus = ucb.UnifiedCapabilityBus()
    bus._register_builtin_capabilities()
    return bus


@pytest.mark.allow_quiet_fallback(reason=_REASON)
def test_builtin_capabilities_have_no_phantom_providers():
    bus = _fresh_builtin_bus()
    leaked = sorted({
        cap.provider_module
        for cap in bus._capabilities.values()
        if cap.provider_module in PHANTOM_MODULES
    })
    assert leaked == [], f"幻影 provider 能力仍被注册: {leaked}"


@pytest.mark.allow_quiet_fallback(reason=_REASON)
def test_real_provider_anchor_capabilities_survive():
    names = {cap.name for cap in _fresh_builtin_bus()._capabilities.values()}
    missing = sorted(set(_REAL_ANCHORS) - names)
    assert missing == [], f"真实 provider 代表能力被误删: {missing}"


@pytest.mark.allow_quiet_fallback(reason=_REASON)
def test_source_has_no_phantom_provider_literals():
    src = Path(ucb.__file__).read_text(encoding="utf-8")
    leaked = sorted(f'"{n}"' for n in PHANTOM_MODULES if f'"{n}"' in src)
    assert leaked == [], f"幻影 provider 名回流源码: {leaked}"
