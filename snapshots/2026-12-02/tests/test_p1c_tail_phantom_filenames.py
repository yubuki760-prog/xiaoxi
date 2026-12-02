"""P1c 尾批（D4）守卫：classifier / self_awareness 幻影文件名清单清退 + 清单只列磁盘现实。

背景：core/project_file_classifier.py 的 EVOLUTION_CORE_PATTERNS 与
core/self_awareness_profile.py 的 UPGRADE_MODULES_PYTHON / SYSTEM_ARCHITECTURE /
数据流与核心模块清单曾声明 21 个磁盘不存在的幻影模块名 + 1 个幻影审计日志文件名
（2026-10-17 实证：全项目无对应 .py，tests 无引用）。
契约（延续 test_p1b 契约③④「清单只列磁盘现实」原则）：
- ① 两文件幻影模块名裸串零命中（含注释；归档注释只许中文泛称，禁英文幻影名回流）；
- ② 清单条目与磁盘现实双向一致：EVOLUTION_CORE_PATTERNS 每项在 core/ 实存，
  UPGRADE_MODULES_PYTHON 每项为实存路径。
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

_TARGETS = (
    ROOT / "core" / "project_file_classifier.py",
    ROOT / "core" / "self_awareness_profile.py",
)

# 21 个幻影模块名（20 个 .py 宿主 + 无 .py 的测试框架名）+ 进化审计日志幻影文件名
PHANTOM_NAMES = (
    "self_repair_engine",
    "causal_analysis_engine",
    "predictive_evolution_engine",
    "version_compatibility",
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
    "evolution_audit_log",
)


def test_no_phantom_names_in_classifier_and_self_awareness() -> None:
    """契约①：两文件幻影模块名裸串零命中（引号声明、注释均不许回流）。"""
    for path in _TARGETS:
        src = path.read_text(encoding="utf-8")
        hit = sorted(n for n in PHANTOM_NAMES if n in src)
        assert not hit, f"{path.name} 残留幻影模块名: {hit}"


def test_evolution_core_patterns_only_lists_existing_files() -> None:
    """契约②a：EVOLUTION_CORE_PATTERNS 只列 core/ 磁盘实存文件。"""
    from core.project_file_classifier import EVOLUTION_CORE_PATTERNS

    missing = sorted(
        name for name in EVOLUTION_CORE_PATTERNS if not (ROOT / "core" / name).is_file()
    )
    assert not missing, f"EVOLUTION_CORE_PATTERNS 列了磁盘不存在的文件: {missing}"


def test_upgrade_modules_python_only_lists_existing_paths() -> None:
    """契约②b：UPGRADE_MODULES_PYTHON 只列实存路径。"""
    from core.self_awareness_profile import SelfAwarenessProfile

    missing = sorted(
        rel
        for rel in SelfAwarenessProfile.UPGRADE_MODULES_PYTHON
        if not (ROOT / rel).is_file()
    )
    assert not missing, f"UPGRADE_MODULES_PYTHON 列了磁盘不存在的路径: {missing}"
