"""GI-20261209-201844-41e769：元进化策略选择接线到本轮执行与历史。

保守默认语义（2026-12-18 用户授权保守最小实现，语义在 GI 证据写明）：
- 策略在补丁执行**前**选定，并约束本轮计划（进入 UpgradeContext 供提示词使用）；
- 本轮实际所用策略写入 report["strategy_used"] 与 UpgradeMemory 历史；
- 策略选择失败保守回落 "default"，不阻塞进化（显式告警，非静默兜底）；
- 元分析推荐与策略库选择并存：meta 推荐存 meta_recommended_strategy，
  策略库选择存 recommended_strategy，不再静默覆盖丢失。
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from core.ai_self_upgrade_engine import AISelfUpgradeEngine  # noqa: E402
from core.self_evolution_engine import SelfEvolutionEngine  # noqa: E402
from core.upgrade_memory import UpgradeMemory  # noqa: E402


def _make_engine(root: Path) -> AISelfUpgradeEngine:
    def llm_advisor(context):
        return {"summary": "测试诊断", "patches": []}

    def validation_runner(apply_patches, project_root):
        return {"success": True, "applied": [], "rejected": []}

    return AISelfUpgradeEngine(
        project_root=root,
        log_callback=lambda *a, **k: None,
        llm_advisor=llm_advisor,
        validation_runner=validation_runner,
    )


def _patch_meta_stages(monkeypatch, recommended="db_pick"):
    """隔离 _report_meta_stages 的真实元进化链路（防止测试写真实策略库）。"""
    monkeypatch.setattr(
        "core.self_evolution_engine.SelfEvolutionEngine.analyze_evolution_effectiveness",
        lambda self, report: {"recommended_strategy": recommended, "quality_score": 0.5},
    )


def test_strategy_selected_before_patch_execution_and_in_report(tmp_path, monkeypatch):
    """策略须在补丁执行前选定，且本轮 report 记录 strategy_used。"""
    events = []

    def fake_select(self, context="", prefer_new=False):
        events.append("select")
        return "cautious", {}

    monkeypatch.setattr(
        "core.evolution_strategy_database.EvolutionStrategyDatabase.select_strategy",
        fake_select,
    )
    import core.ai_self_upgrade_engine as asue

    orig_apply = asue._run_apply_plan_patches

    def tracking_apply(engine, plan, apply_patches):
        events.append("apply")
        return orig_apply(engine, plan, apply_patches)

    monkeypatch.setattr(asue, "_run_apply_plan_patches", tracking_apply)
    _patch_meta_stages(monkeypatch)

    engine = _make_engine(tmp_path)
    report = engine.run(apply_patches=False, user_requirement="测试需求")

    assert "select" in events and "apply" in events
    assert events.index("select") < events.index("apply"), "策略必须在补丁执行前选定"
    assert report.get("strategy_used") == "cautious"


def test_strategy_used_recorded_in_upgrade_memory_history(tmp_path):
    """UpgradeMemory 历史记录必须保留本轮 strategy_used。"""
    um = UpgradeMemory(tmp_path)
    um.record({"user_requirement": "测试需求", "strategy_used": "cautious"})
    history = um.load().get("history", [])
    assert history and history[-1].get("strategy_used") == "cautious"


def test_strategy_selection_failure_falls_back_default_conservatively(tmp_path, monkeypatch):
    """策略选择失败保守回落 default，进化不被阻塞。"""

    def broken_select(self, context="", prefer_new=False):
        raise RuntimeError("策略库不可用")

    monkeypatch.setattr(
        "core.evolution_strategy_database.EvolutionStrategyDatabase.select_strategy",
        broken_select,
    )
    _patch_meta_stages(monkeypatch)

    engine = _make_engine(tmp_path)
    report = engine.run(apply_patches=False, user_requirement="测试需求")

    assert report.get("strategy_used") == "default"


def test_meta_recommended_strategy_not_overwritten_by_strategy_db(tmp_path, monkeypatch):
    """meta 分析推荐不被策略库选择静默覆盖：两者并存。"""
    engine = SelfEvolutionEngine(log_callback=lambda *a, **k: None)
    monkeypatch.setattr(engine, "_ensure_quality_guardian", lambda: None)
    monkeypatch.setattr(
        engine, "_ensure_meta_engine",
        lambda: type("M", (), {"analyze_and_optimize": lambda self, h, r: {
            "optimized_strategy": "meta_pick", "insights": [], "score": 0.9}})(),
    )
    monkeypatch.setattr(
        engine, "_ensure_strategy_db",
        lambda: type("D", (), {"select_strategy": lambda self, context="", prefer_new=False: ("db_pick", {})})(),
    )

    result = engine.analyze_evolution_effectiveness({"user_requirement": "x"})

    assert result.get("recommended_strategy") == "db_pick"
    assert result.get("meta_recommended_strategy") == "meta_pick"
