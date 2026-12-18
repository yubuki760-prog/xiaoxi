"""GI-20261213-002358-9dbec1：config_governance learn_from_source 生产自动学习（保守接线）。

保守裁决语义（默认关闭 + 冲突不学）：
- 自动学习默认关闭：仅 CONFIG_GOVERNANCE_AUTO_LEARN=1（或 enabled=True 显式开启）才扫描调用方源码；
- 作用域：默认只扫 core/ 顶层 *.py；非 .py / 不存在路径跳过；
- 冲突：同名不同默认值不学习不覆盖（首个调用方胜出），冲突进 get_report() 审计；
- 生产链真实接线：config.__getattr__ → resolve_with_evidence 首触一次性引导（one-shot）。
"""
import os
from pathlib import Path

import pytest


def test_auto_learn_disabled_by_default(tmp_path):
    from core.config_governance_engine import ConfigGovernanceEngine, auto_learn_callers

    eng = ConfigGovernanceEngine()
    src = tmp_path / "caller_a.py"
    src.write_text("getattr(config, 'GI_AL_DISABLED_X', 7)", encoding="utf-8")
    audit = auto_learn_callers(paths=[str(src)], engine=eng)
    assert audit["enabled"] is False
    assert audit["scanned_files"] == 0 and audit["learned"] == 0
    assert eng.get_learned_defaults() == {}


def test_auto_learn_enabled_learns_unambiguous(tmp_path):
    from core.config_governance_engine import ConfigGovernanceEngine, auto_learn_callers

    eng = ConfigGovernanceEngine()
    src = tmp_path / "caller_a.py"
    src.write_text("v = getattr(config, 'GI_AL_LEARN_A', 123)", encoding="utf-8")
    audit = auto_learn_callers(enabled=True, paths=[str(src)], engine=eng)
    assert audit["enabled"] is True
    assert audit["learned"] == 1
    assert eng.resolve("GI_AL_LEARN_A") == 123  # R1 学习值胜出
    assert eng.get_report()["auto_learn"]["enabled"] is True


def test_conflict_first_wins_and_recorded(tmp_path):
    from core.config_governance_engine import ConfigGovernanceEngine, auto_learn_callers

    eng = ConfigGovernanceEngine()
    a = tmp_path / "caller_a.py"
    a.write_text("getattr(config, 'GI_AL_CONFLICT_K', 1)", encoding="utf-8")
    b = tmp_path / "caller_b.py"
    b.write_text("getattr(config, 'GI_AL_CONFLICT_K', 2)", encoding="utf-8")
    audit = auto_learn_callers(enabled=True, paths=[str(a), str(b)], engine=eng)
    assert audit["learned"] == 1
    assert audit["skipped_conflicts"] == 1
    assert eng.resolve("GI_AL_CONFLICT_K") == 1  # 首个调用方胜出，不被后写翻转
    conflicts = eng.get_report()["learn_conflicts"]
    assert conflicts and conflicts[0]["name"] == "GI_AL_CONFLICT_K"
    assert conflicts[0]["kept"] == 1 and conflicts[0]["skipped"] == 2


def test_same_value_multiple_callers_no_conflict(tmp_path):
    from core.config_governance_engine import ConfigGovernanceEngine, auto_learn_callers

    eng = ConfigGovernanceEngine()
    a = tmp_path / "caller_a.py"
    a.write_text("getattr(config, 'GI_AL_SAME_K', 5)", encoding="utf-8")
    b = tmp_path / "caller_b.py"
    b.write_text("getattr(config, 'GI_AL_SAME_K', 5)", encoding="utf-8")
    audit = auto_learn_callers(enabled=True, paths=[str(a), str(b)], engine=eng)
    assert audit["learned"] == 2
    assert audit["skipped_conflicts"] == 0
    assert eng.get_report()["learn_conflicts"] == []
    assert eng.resolve("GI_AL_SAME_K") == 5


def test_scope_filters_non_py_and_missing(tmp_path):
    from core.config_governance_engine import ConfigGovernanceEngine, auto_learn_callers

    eng = ConfigGovernanceEngine()
    py = tmp_path / "ok.py"
    py.write_text("getattr(config, 'GI_AL_SCOPE_K', 9)", encoding="utf-8")
    txt = tmp_path / "note.txt"
    txt.write_text("getattr(config, 'GI_AL_SCOPE_TXT', 1)", encoding="utf-8")
    audit = auto_learn_callers(
        enabled=True,
        paths=[str(py), str(txt), str(tmp_path / "missing.py")],
        engine=eng,
    )
    assert audit["scanned_files"] == 1
    assert audit["learned"] == 1
    assert eng.get_learned_defaults() == {"GI_AL_SCOPE_K": 9}


def test_env_switch_semantics(tmp_path, monkeypatch):
    from core.config_governance_engine import AUTO_LEARN_ENV, ConfigGovernanceEngine, auto_learn_callers

    eng = ConfigGovernanceEngine()
    src = tmp_path / "caller_a.py"
    src.write_text("getattr(config, 'GI_AL_ENV_K', 3)", encoding="utf-8")

    monkeypatch.setenv(AUTO_LEARN_ENV, "1")
    audit = auto_learn_callers(paths=[str(src)], engine=eng)
    assert audit["enabled"] is True and audit["learned"] == 1

    eng2 = ConfigGovernanceEngine()
    monkeypatch.setenv(AUTO_LEARN_ENV, "0")
    audit2 = auto_learn_callers(paths=[str(src)], engine=eng2)
    assert audit2["enabled"] is False and eng2.get_learned_defaults() == {}


def test_production_chain_one_shot(monkeypatch):
    import core.config as config_mod
    import core.config_governance_engine as cge

    calls = []

    def _spy(**kwargs):
        calls.append(kwargs)
        return {"enabled": True, "triggered_at": "", "scanned_files": 0,
                "learned": 0, "skipped_conflicts": 0, "errors": []}

    monkeypatch.setenv(cge.AUTO_LEARN_ENV, "1")
    monkeypatch.setattr(cge, "auto_learn_callers", _spy)
    cge.reset_instance_for_test()
    try:
        getattr(config_mod, "GI_AL_CHAIN_PROBE_A", None)
        getattr(config_mod, "GI_AL_CHAIN_PROBE_B", None)
        assert len(calls) == 1, "生产链（resolve_with_evidence 首触）应一次性引导自动学习"
    finally:
        cge.reset_instance_for_test()


def test_production_chain_respects_disabled(monkeypatch):
    import core.config as config_mod
    import core.config_governance_engine as cge

    calls = []

    def _spy(**kwargs):
        calls.append(kwargs)
        return {"enabled": False, "triggered_at": "", "scanned_files": 0,
                "learned": 0, "skipped_conflicts": 0, "errors": []}

    monkeypatch.delenv(cge.AUTO_LEARN_ENV, raising=False)
    monkeypatch.setattr(cge, "auto_learn_callers", _spy)
    cge.reset_instance_for_test()
    try:
        getattr(config_mod, "GI_AL_CHAIN_OFF_A", None)
        getattr(config_mod, "GI_AL_CHAIN_OFF_B", None)
        assert calls == [], "默认关闭时生产链不得触发任何扫描（零行为变化）"
    finally:
        cge.reset_instance_for_test()


def test_learn_from_source_default_overwrite_unchanged():
    from core.config_governance_engine import ConfigGovernanceEngine

    eng = ConfigGovernanceEngine()
    n1 = eng.learn_from_source("a.py", "getattr(config, 'GI_AL_OVR_K', 1)")
    n2 = eng.learn_from_source("b.py", "getattr(config, 'GI_AL_OVR_K', 2)")
    assert n1 == 1 and n2 == 1  # 既有默认语义（覆盖）保持不变
    assert eng.resolve("GI_AL_OVR_K") == 2
