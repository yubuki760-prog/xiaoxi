# -*- coding: utf-8 -*-
"""风险自适应引擎 × 极端进化执行器 集成接线护栏（断链家族 #3）。

2026-10-07 修复断链家族 #3：core/risk_adaptive_engine.py 与
core/extreme_evolution_executor.py 两个集成目标模块整体缺失
（全项目 + backup_files 全快照均无源），enhanced_self_healing 的
find_spec/hasattr 静默守卫使回退执行链整体失效：
  - 5 个回退执行策略（最小补丁/上下文扩展/替代方案/部分应用/分解）
    永远返回 False（"extreme_evolution_executor not found"）；
  - adjust_risk_after_failure 风险回写被静默跳过（回路饿死）；
  - ai_self_upgrade_engine 的 risk_engine/extreme_executor 永远标 "failed"；
另有负载断链：generate_fallback_plan 的 execution_payload 从未填充
可执行 operations，payload.get("operations") 永远为空列表，
即使执行器存在也只会跑空批次。

本文件锁定（打地鼠标注——测试即护栏，绕过即失败）：
1. 两模块真实存在且契约完整（含能力总线登记的全部能力名）；
2. 工厂名/签名兼容两种历史调用样式（无参与 project_root，str/Path 均收）；
3. execute_batch 真实执行文件操作且支持原子提交与回滚；
4. 风险自适应真实学习（record_outcome 影响后续 assess）且状态持久化；
5. generate_fallback_plan 的负载必须携带真实 operations（闭合断链）；
6. _IntegrationHelper 禁 hasattr/find_spec 静默守卫，必须真实接线；
7. 集成异常绝不向上抛毁掉自愈主流程。
"""

import inspect
import json
from pathlib import Path

import pytest

import core.enhanced_self_healing as esh
import core.extreme_evolution_executor as xev
import core.risk_adaptive_engine as rad


# ----------------------------------------------------------------------
# 帮手
# ----------------------------------------------------------------------

def _write_op(path, content):
    return {"action": "write", "file": str(path), "content": content}


def _replace_op(path, old, new):
    return {"action": "replace", "file": str(path), "old": old, "new": new}


class _BoomExecutor:
    def execute_batch(self, plan):
        raise RuntimeError("executor boom")

    def execute_cross_file_refactor(self, operations, description=""):
        raise RuntimeError("executor boom")


class _BoomRiskEngine:
    def record_outcome(self, *args, **kwargs):
        raise RuntimeError("risk boom")

    def assess_operation_risk(self, *args, **kwargs):
        raise RuntimeError("risk boom")


# ----------------------------------------------------------------------
# 1. 风险自适应引擎：双工厂 + 契约
# ----------------------------------------------------------------------

def test_risk_engine_dual_factory_and_contract(tmp_path):
    # 无参工厂（enhanced_self_healing 的历史调用样式）
    engine = rad.get_risk_engine()
    # 带 project_root 工厂（ai_self_upgrade_engine 的历史调用样式，str/Path 均收）
    engine2 = rad.get_risk_adaptive_engine(str(tmp_path))
    engine3 = rad.get_risk_adaptive_engine(tmp_path)
    assert engine is not None and engine2 is not None and engine3 is not None

    assessment = engine.assess_operation_risk("batch", [], {})
    data = assessment.to_dict()
    assert "risk_level" in data
    assert "risk_score" in data
    assert "success_probability" in data
    assert data["risk_level"] in {"low", "medium", "high", "critical"}
    assert 0.0 <= float(data["risk_score"]) <= 1.0

    tolerance = engine.calculate_risk_tolerance({})
    assert "tolerance" in tolerance
    assert 0.0 <= float(tolerance["tolerance"]) <= 1.0

    # 能力总线登记的能力名必须是模块级可调用（总线按 provider_module 反射调用）
    assert callable(rad.assess_operation_risk)
    assert callable(rad.calculate_risk_tolerance)


def test_record_outcome_adapts_future_assessment(tmp_path):
    engine = rad.get_risk_adaptive_engine(tmp_path)
    ctx = {"domain": "healing", "language": "python"}
    before = engine.assess_operation_risk("batch", ["a.py"], ctx).to_dict()

    for _ in range(6):
        engine.record_outcome(
            domain="healing",
            language="python",
            operation_type="batch",
            success=False,
            regression=True,
            details={"error": "x"},
            files_modified=["a.py"],
        )

    after = engine.assess_operation_risk("batch", ["a.py"], ctx).to_dict()
    assert float(after["success_probability"]) < float(before["success_probability"])
    assert float(after["risk_score"]) > float(before["risk_score"])


def test_risk_state_persists_across_instances(tmp_path):
    engine = rad.get_risk_adaptive_engine(tmp_path)
    engine.record_outcome(
        domain="writing",
        language="python",
        operation_type="write",
        success=True,
        regression=False,
        details={},
        files_modified=["novel.txt"],
    )

    state_path = tmp_path / "data" / "self_awareness" / "risk_adaptive_state.json"
    assert state_path.exists()

    fresh = rad.RiskAdaptiveEngine(project_root=tmp_path)
    data = fresh.assess_operation_risk("write", [], {"domain": "writing"}).to_dict()
    assert float(data["success_probability"]) > 0.5


def test_unknown_operation_matches_legacy_wildcard_bucket(tmp_path):
    state_path = tmp_path / "data" / "self_awareness" / "risk_adaptive_state.json"
    state_path.parent.mkdir(parents=True)
    state_path.write_text(json.dumps({"domains": {"healing|python|-": {
        "attempts": 4, "successes": 0, "failures": 4, "regressions": 2, "recent": []
    }}}), encoding="utf-8")
    engine = rad.RiskAdaptiveEngine(tmp_path)

    assessment = engine.assess_operation_risk("batch", [], {
        "domain": "healing", "language": "python"
    })

    assert assessment.sample_size == 4
    assert assessment.success_probability < 0.5


def test_missing_operation_still_aggregates_all_operation_buckets(tmp_path):
    state_path = tmp_path / "data" / "self_awareness" / "risk_adaptive_state.json"
    state_path.parent.mkdir(parents=True)
    state_path.write_text(json.dumps({"domains": {"healing|python|batch": {
        "attempts": 2, "successes": 0, "failures": 2, "regressions": 0, "recent": []
    }}}), encoding="utf-8")
    engine = rad.RiskAdaptiveEngine(tmp_path)

    assessment = engine.assess_operation_risk(None, [], {
        "domain": "healing", "language": "python"
    })

    assert assessment.operation == "unknown"
    assert assessment.sample_size == 2


def test_corrupt_counter_does_not_block_future_learning(tmp_path):
    state_path = tmp_path / "data" / "self_awareness" / "risk_adaptive_state.json"
    state_path.parent.mkdir(parents=True)
    state_path.write_text(json.dumps({"domains": {"healing|python|batch": {
        "attempts": "bad", "successes": None, "failures": 2,
        "regressions": object().__class__.__name__, "recent": None
    }}}), encoding="utf-8")
    engine = rad.RiskAdaptiveEngine(tmp_path)

    assert engine.record_outcome("healing", "python", "batch", True, False, {}, []) is None
    assessment = engine.assess_operation_risk("batch", [], {
        "domain": "healing", "language": "python"
    })

    assert assessment.sample_size == 1
    assert assessment.success_probability == 2 / 3
    saved = json.loads(state_path.read_text(encoding="utf-8"))
    bucket = saved["domains"]["healing|python|batch"]
    assert bucket["attempts"] == 1 and bucket["successes"] == 1
    assert bucket["recent"]


def test_risk_engine_survives_junk_input(tmp_path):
    engine = rad.get_risk_adaptive_engine(tmp_path)
    # 乱入参数不得上抛（自愈主流程不得被集成毁掉），且返回值必须符合契约
    assessment = engine.assess_operation_risk(None, "not-a-list", None)
    recorded = engine.record_outcome(None, None, None, "not-bool", None, None, None)
    tolerance = engine.calculate_risk_tolerance(None)
    # 真实断言①：assess_operation_risk 乱参仍返回 RiskAssessment（非 str operation 归一为 "unknown"）
    assert assessment is not None, "乱参 assess_operation_risk 不得返回 None"
    assert hasattr(assessment, "to_dict"), "乱参 assess_operation_risk 必须返回 RiskAssessment 对象"
    data = assessment.to_dict()
    assert isinstance(data, dict) and "risk_score" in data, "RiskAssessment.to_dict 必须产出含 risk_score 的字典"
    # 真实断言②：record_outcome 契约返回 None（绝不向上抛）
    assert recorded is None, "乱参 record_outcome 必须静默返回 None，不得上抛"
    # 真实断言③：calculate_risk_tolerance 乱参仍返回字典（绝不向上抛）
    assert isinstance(tolerance, dict), "乱参 calculate_risk_tolerance 必须返回字典"


# ----------------------------------------------------------------------
# 2. 极端进化执行器：双工厂 + 真实执行 + 原子回滚
# ----------------------------------------------------------------------

def test_executor_dual_factory_and_plan_shape(tmp_path):
    # 两种历史调用样式：无参（enhanced_self_healing）与带 project_root
    # （ai_self_upgrade_engine: get_extreme_executor(self.project_root)）
    ex1 = xev.get_extreme_executor()
    ex2 = xev.get_extreme_executor(tmp_path)
    assert ex1 is not None and ex2 is not None

    plan = xev.BatchExecutionPlan(
        operations=[{"action": "write", "file": "a.txt", "content": "hi"}],
        description="d",
    )
    assert len(plan.operations) == 1
    assert plan.description == "d"

    assert callable(xev.execute_batch)
    assert callable(xev.execute_cross_file_refactor)


def test_execute_batch_applies_real_file_operations(tmp_path):
    ex = xev.get_extreme_executor(tmp_path)
    target = tmp_path / "t.txt"
    target.write_text("hello world", encoding="utf-8")

    plan = xev.BatchExecutionPlan(
        operations=[
            _write_op(tmp_path / "new.txt", "N"),
            _replace_op(target, "world", "筱溪"),
            {"action": "append", "file": "new.txt", "content": "!"},
        ],
        description="real writes",
    )
    result = ex.execute_batch(plan)

    assert result.overall_success is True
    assert result.to_dict()["overall_success"] is True
    assert (tmp_path / "new.txt").read_text(encoding="utf-8") == "N!"
    assert "筱溪" in target.read_text(encoding="utf-8")

    # 模块级入口须接受裸 dict（能力总线按名字反射调用时传的是 dict）
    flat = xev.execute_batch(
        {"operations": [_write_op(tmp_path / "flat.txt", "F")], "description": "flat"}
    )
    assert flat.overall_success is True
    assert (tmp_path / "flat.txt").read_text(encoding="utf-8") == "F"


def test_execute_batch_atomic_rollback_on_failure(tmp_path):
    ex = xev.get_extreme_executor(tmp_path)
    f1 = tmp_path / "a.txt"
    f2 = tmp_path / "b.txt"
    f1.write_text("A1", encoding="utf-8")
    f2.write_text("B1", encoding="utf-8")

    plan = xev.BatchExecutionPlan(
        operations=[
            _replace_op(f1, "A1", "A2"),
            _replace_op(f2, "MISSING", "B2"),  # 必然失败
            _write_op(tmp_path / "c.txt", "C"),
        ],
        description="rollback",
    )
    result = ex.execute_batch(plan)

    assert result.overall_success is False
    assert result.rolled_back is True
    # 已应用的必须回滚，未执行的不得存在——原子提交语义
    assert f1.read_text(encoding="utf-8") == "A1"
    assert f2.read_text(encoding="utf-8") == "B1"
    assert not (tmp_path / "c.txt").exists()


def test_execute_cross_file_refactor_is_atomic(tmp_path):
    ex = xev.get_extreme_executor(tmp_path)
    (tmp_path / "m1.py").write_text("def foo():\n    return foo()\n", encoding="utf-8")
    (tmp_path / "m2.py").write_text("import m1\nm1.foo()\n", encoding="utf-8")

    result = ex.execute_cross_file_refactor(
        [
            {"file": "m1.py", "old": "foo", "new": "bar"},
            {"file": "m2.py", "old": "foo", "new": "bar"},
        ],
        description="rename foo->bar",
    )
    assert result.overall_success is True
    assert "foo" not in (tmp_path / "m1.py").read_text(encoding="utf-8")
    assert "foo" not in (tmp_path / "m2.py").read_text(encoding="utf-8")
    assert "bar" in (tmp_path / "m1.py").read_text(encoding="utf-8")


# ----------------------------------------------------------------------
# 3. 集成接线：_IntegrationHelper 禁静默守卫 + 负载断链闭合
# ----------------------------------------------------------------------

def test_integration_helper_wired_without_silent_guard():
    src = inspect.getsource(esh._IntegrationHelper)
    # 必须真实接线（打地鼠标注——去掉真实调用即测试失败）
    assert ".execute_batch(" in src
    assert ".assess_operation_risk(" in src
    assert ".record_outcome(" in src
    # 禁静默守卫/存在性探测降级（双引号与单引号样式都封死）
    banned = [
        'hasattr(executor, "execute_batch")',
        "hasattr(executor, 'execute_batch')",
        'hasattr(engine, "assess_operation_risk")',
        "hasattr(engine, 'assess_operation_risk')",
        'hasattr(engine, "record_outcome")',
        "hasattr(engine, 'record_outcome')",
        "find_spec",
    ]
    for token in banned:
        assert token not in src, f"静默守卫残留: {token}"


def test_fallback_payload_carries_real_operations():
    """闭合负载断链：execution_payload 必须携带可执行 operations。"""
    sh = esh.EnhancedSelfHealing.__new__(esh.EnhancedSelfHealing)
    sh.detect_failure_pattern = lambda sig: None
    analysis = esh.FailureAnalysis(
        affected_files=["a.py"], failure_signature="sig"
    )

    orig = {
        "aggression_level": 0.8,
        "operations": [
            {"action": "replace", "file": "a.py", "old": "x", "new": "y"},
            {"action": "replace", "file": "a.py", "old": "p", "new": "q"},
        ],
    }
    plan = sh.generate_fallback_plan(analysis, orig)
    by_strategy = {op.strategy: op.execution_payload for op in plan.fallback_operations}

    # 最小补丁：reduce_to_single_change → 只保留第一个操作
    minimal = by_strategy[esh.FallbackStrategy.MINIMAL_PATCH]
    assert minimal.get("operations") == [orig["operations"][0]]

    # 分解：逐个小补丁
    decomp = by_strategy[esh.FallbackStrategy.DECOMPOSITION]
    assert decomp.get("steps") == [[orig["operations"][0]], [orig["operations"][1]]]

    # 部分应用：safe_operations 非空
    partial = by_strategy[esh.FallbackStrategy.PARTIAL_APPLICATION]
    assert partial.get("safe_operations")

    # 兼容合成形态：old_text/new_text + file
    orig2 = {"aggression_level": 0.5, "file": "b.py", "old_text": "L1", "new_text": "L2"}
    plan2 = sh.generate_fallback_plan(analysis, orig2)
    minimal2 = {
        op.strategy: op.execution_payload for op in plan2.fallback_operations
    }[esh.FallbackStrategy.MINIMAL_PATCH]
    assert minimal2.get("operations")
    assert minimal2["operations"][0].get("file") == "b.py"
    assert minimal2["operations"][0].get("old") == "L1"

    # 兼容合成形态：content + file → 写入操作
    orig3 = {"aggression_level": 0.5, "file": "c.py", "content": "print(1)"}
    plan3 = sh.generate_fallback_plan(analysis, orig3)
    minimal3 = {
        op.strategy: op.execution_payload for op in plan3.fallback_operations
    }[esh.FallbackStrategy.MINIMAL_PATCH]
    assert minimal3.get("operations")
    assert minimal3["operations"][0].get("content") == "print(1)"


def test_integration_failures_do_not_raise(monkeypatch):
    """集成层任何异常都不得上抛毁掉自愈主流程。"""
    monkeypatch.setattr(xev, "get_extreme_executor", lambda *a, **k: _BoomExecutor())
    ok, info = esh._IntegrationHelper.retry_with_extreme_executor(
        {"type": "batch", "operations": [], "description": "x"}
    )
    assert ok is False
    assert isinstance(info, str) and info

    monkeypatch.setattr(rad, "get_risk_engine", lambda *a, **k: _BoomRiskEngine())
    esh._IntegrationHelper.adjust_risk_after_failure(
        "healing", "python", "batch", False, True, {}, ["f.py"]
    )
    assessment = esh._IntegrationHelper.get_risk_assessment("batch", ["f.py"], {})
    assert assessment is not None


# ----------------------------------------------------------------------
# 4. 风险画像契约：升级报告消费的四键 + 极端模式生命周期
# ----------------------------------------------------------------------


def test_risk_profile_contract_for_upgrade_report(tmp_path):
    """ai_self_upgrade_engine L634 消费契约：四键齐全且类型正确。"""
    engine = rad.RiskAdaptiveEngine(project_root=tmp_path)
    profile = engine.get_risk_profile()
    assert {"overall_tolerance", "caution_level",
            "extreme_mode_enabled", "extreme_mode_expires"} <= set(profile)
    assert isinstance(profile["overall_tolerance"], float)
    assert profile["caution_level"] in ("aggressive", "balanced", "cautious")
    assert profile["extreme_mode_enabled"] is False
    assert profile["extreme_mode_expires"] is None


def test_extreme_mode_lifecycle_and_persistence(tmp_path):
    """极端模式窗口：开启→跨实例持久→耗尽自动失效。"""
    engine = rad.RiskAdaptiveEngine(project_root=tmp_path)
    assert engine.enable_extreme_mode(duration_minutes=30) is True
    profile = engine.get_risk_profile()
    assert profile["extreme_mode_enabled"] is True
    assert isinstance(profile["extreme_mode_expires"], str)
    assert profile["extreme_mode_expires"]

    fresh = rad.RiskAdaptiveEngine(project_root=tmp_path)
    assert fresh.get_risk_profile()["extreme_mode_enabled"] is True

    assert fresh.enable_extreme_mode(duration_minutes=0) is True
    expired = fresh.get_risk_profile()
    assert expired["extreme_mode_enabled"] is False
    assert expired["extreme_mode_expires"] is None


def test_risk_profile_tolerance_reflects_history(tmp_path):
    """画像容忍度必须反映真实历史，不得恒定常量。

    （ai_self_upgrade_engine L633/L1005 语义：历史成功率高→更激进。）
    """
    engine = rad.RiskAdaptiveEngine(project_root=tmp_path)
    for _ in range(4):
        engine.record_outcome("writing", "python", "write", True, False, {}, ["a.txt"])
    profile = engine.get_risk_profile()
    assert float(profile["overall_tolerance"]) > 0.5
    assert profile["caution_level"] in ("aggressive", "balanced")


def test_extreme_retry_activates_extreme_mode_window(tmp_path):
    """极端重试执行前必须激活极端模式窗口，时长取自配置 extreme_mode_duration。

    （ai_self_upgrade_engine L1005「极端模式可以临时启用（30分钟）」语义落点；
    adaptive_configuration_system.extreme_mode_duration 参数的唯一消费点。）
    """
    import core.adaptive_configuration_system as acs

    engine = rad.RiskAdaptiveEngine(project_root=tmp_path)

    class _FakeResult:
        overall_success = True

    class _FakeExecutor:
        def execute_batch(self, plan):
            profile = engine.get_risk_profile()
            assert profile["extreme_mode_enabled"] is True, "执行时窗口必须已激活"
            assert profile["extreme_mode_expires"], "窗口过期时间必须可查"
            return _FakeResult()

    def _fake_config(param_name, default=None):
        if param_name == "extreme_mode_duration":
            return 45.0
        return default

    import types
    import builtins
    fake_exec_mod = types.SimpleNamespace(
        get_extreme_executor=lambda *a, **k: _FakeExecutor(),
        BatchExecutionPlan=lambda **kw: kw,
    )
    fake_cfg_mod = types.SimpleNamespace(
        get_adaptive_config=lambda *a, **k: types.SimpleNamespace(
            get_parameter=_fake_config))

    def _stub_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "core.extreme_evolution_executor":
            return fake_exec_mod
        if name == "core.adaptive_configuration_system":
            return fake_cfg_mod
        if name == "core.risk_adaptive_engine":
            return types.SimpleNamespace(get_risk_engine=lambda *a, **k: engine)
        return builtins.__import__(name, globals, locals, fromlist, level)

    esh.__dict__["__import__"] = _stub_import
    try:
        ok, msg = esh._IntegrationHelper.retry_with_extreme_executor(
            {"type": "batch", "operations": [{"action": "append", "path": "x", "content": "y"}],
             "description": "t"})
    finally:
        esh.__dict__.pop("__import__", None)

    assert ok is True, msg
    profile = engine.get_risk_profile()
    assert profile["extreme_mode_enabled"] is True
    assert profile["extreme_mode_expires"]
    # 时长语义：45 分钟窗口（校验从配置读取而非硬编码 30）
    from datetime import datetime
    remaining = (datetime.fromisoformat(profile["extreme_mode_expires"])
                 - datetime.now()).total_seconds()
    assert remaining > 40 * 60, f"窗口应按配置 45 分钟开启，实际剩余 {remaining:.0f}s"


def test_extreme_retry_result_feeds_risk_history(tmp_path):
    """极端重试的执行结果必须回流风险画像（历史反映真实执行）。

    （ai_self_upgrade_engine L1001「进化激进度量…历史成功率」语义落点；
    断链：执行器结果从未进 record_outcome → 画像永远无历史。）
    """
    engine = rad.RiskAdaptiveEngine(project_root=tmp_path)

    class _FakeResult:
        overall_success = True

    class _FakeExecutor:
        def execute_batch(self, plan):
            return _FakeResult()

    import types
    import builtins
    fake_exec_mod = types.SimpleNamespace(
        get_extreme_executor=lambda *a, **k: _FakeExecutor(),
        BatchExecutionPlan=lambda **kw: kw,
    )
    fake_cfg_mod = types.SimpleNamespace(
        get_adaptive_config=lambda *a, **k: types.SimpleNamespace(
            get_parameter=lambda n, d=None: 5.0 if n == "extreme_mode_duration" else d))

    def _stub_import(name, globals=None, locals=None, fromlist=(), level=0):
        if name == "core.extreme_evolution_executor":
            return fake_exec_mod
        if name == "core.adaptive_configuration_system":
            return fake_cfg_mod
        if name == "core.risk_adaptive_engine":
            return types.SimpleNamespace(get_risk_engine=lambda *a, **k: engine)
        return builtins.__import__(name, globals, locals, fromlist, level)

    esh.__dict__["__import__"] = _stub_import
    try:
        ok, msg = esh._IntegrationHelper.retry_with_extreme_executor(
            {"type": "batch", "operations": [{"action": "append", "path": "x", "content": "y"}],
             "description": "t"})
    finally:
        esh.__dict__.pop("__import__", None)

    assert ok is True, msg
    with engine._lock:
        buckets = engine._match_buckets(engine._ensure_loaded(), "healing", "", "batch")
    attempts = sum(int(b.get("attempts", 0)) for b in buckets)
    successes = sum(int(b.get("successes", 0)) for b in buckets)
    assert attempts >= 1, "执行结果必须回流画像（历史不得为空）"
    assert successes >= 1, "成功执行必须记为 survived"
