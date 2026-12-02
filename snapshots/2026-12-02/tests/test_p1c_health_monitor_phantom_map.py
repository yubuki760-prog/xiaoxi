# -*- coding: utf-8 -*-
"""P1c-2 守卫：system_health_monitor 监控映射禁指向幻影模块（2026-10-17）。

背景：`_check_module_importable` 的 module_file_map 曾把 "risk_engine" 映射到幻影
`core.global_operation_risk_manager`（磁盘不存在），导入检查永久失败 →
健康分恒 0.0 + import_failure 假告警。真实风险引擎是 `core.risk_adaptive_engine`
（见 tests/test_risk_and_executor_integration_wiring.py 双工厂契约）。

契约（与 test_ai_self_upgrade_phantom_getters「清单/映射只列磁盘现实」同源）：
system_health_monitor 源码内禁止出现任何 `core.<幻影模块>` 路径；
"risk_engine" 监控映射必须指向可导入的真实模块。
"""
from pathlib import Path

import pytest

from core import system_health_monitor as shm

# 17 幻影模块契约名单（与 tests/test_ai_self_upgrade_phantom_getters.py
# PHANTOM_MODULES 一致，此处自带副本参照 test_dynamic_core_protection_category_rules 先例）
PHANTOM_MODULES = (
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

_REASON = (
    "core/__init__ 启动防护副作用，与 P1c-2 监控映射断言无关"
)


@pytest.mark.allow_quiet_fallback(reason=_REASON)
def test_source_has_no_phantom_core_paths():
    """system_health_monitor 源码内不得出现任何 core.<幻影模块> 路径。"""
    src = Path(shm.__file__).read_text(encoding="utf-8")
    leaked = sorted(f"core.{n}" for n in PHANTOM_MODULES if f"core.{n}" in src)
    assert leaked == [], f"幻影模块路径泄漏: {leaked}"


@pytest.mark.allow_quiet_fallback(reason=_REASON)
def test_risk_engine_mapping_is_importable(tmp_path):
    """"risk_engine" 监控映射必须指向可导入的真实模块（禁永久假导入失败）。"""
    monitor = shm.SystemHealthMonitor(project_root=tmp_path)
    ok, err = monitor._check_module_importable("risk_engine")
    assert ok is True, f"risk_engine 映射不可导入: {err}"
