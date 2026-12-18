"""GI-20261215-181140-bc905d：跨能力编排真实执行闭环（保守最小）。

保守裁决语义（默认与既有行为逐字节一致）：
- execute=False（默认）：仅记录联动，execution_status=recorded_only，不声称能力已升级（既有诚实契约不变）；
- execute=True：真实执行编排器自有步骤——自学习真实落库（save_cross_project_experience）、
  开关真实应用（core.config 运行期属性）、需求真实路由（route_requirement 真实记录）；
  upgraded_learning_ability 仅在自学习落库凭据（exp_id 非空）成立时为 True；
  引擎补丁不在编排器自动应用（engine_patch.executed=False + 显式原因），由真实升级会话 proof 链负责；
- 真实执行任何异常只进 executed_actions，不阻塞调用方（诚实降记联动，不虚报）。
"""
from __future__ import annotations


def _patch_learning(monkeypatch, return_id="exp-42"):
    import core.self_learning_engine as sle

    calls = {}

    class _StubEngine:
        """替换模块属性，构造不触网不落库（真实构造会做网络探测，触发测试红线）。"""

        def save_cross_project_experience(self, *, project_id, topic, solution, confidence=0.7, tags=None):
            calls["args"] = {"project_id": project_id, "topic": topic, "tags": tags}
            return return_id

    monkeypatch.setattr(sle, "SelfLearningEngine", _StubEngine)
    return calls


def test_default_execute_false_byte_identical(tmp_path):
    from core.cross_capability_orchestrator import CrossCapabilityOrchestrator

    result = CrossCapabilityOrchestrator(tmp_path).engine_upgrade_learning("增强学习")

    assert result["upgraded_learning_ability"] is False
    assert result["execution_status"] == "recorded_only"
    assert "未执行" in result["message"]
    assert "executed_actions" not in result
    assert "engine_patch" not in result


def test_engine_upgrade_execute_real_learning(tmp_path, monkeypatch):
    import core.config as config
    from core.cross_capability_orchestrator import CrossCapabilityOrchestrator

    calls = _patch_learning(monkeypatch)
    monkeypatch.setattr(config, "ENABLE_SELF_LEARNING_LLM", False)

    result = CrossCapabilityOrchestrator(tmp_path).engine_upgrade_learning("增强学习", execute=True)

    assert result["execution_status"] == "executed"
    assert result["upgraded_learning_ability"] is True
    assert result["link_recorded"] is True
    actions = {a["action"]: a for a in result["executed_actions"]}
    assert actions["learning_experience_persisted"]["ok"] is True
    assert actions["learning_experience_persisted"]["experience_id"] == "exp-42"
    assert actions["learning_switch_applied"]["switch"] == "ENABLE_SELF_LEARNING_LLM"
    assert actions["learning_switch_applied"]["before"] is False
    assert actions["learning_switch_applied"]["after"] is True
    assert actions["requirement_routed"]["ok"] is True
    assert actions["requirement_routed"]["target"]
    assert result["engine_patch"]["executed"] is False
    assert "SelfEngineUpgradeSession" in result["engine_patch"]["reason"]
    # 真实开关已应用到运行期 config（monkeypatch 退出自动还原）
    assert getattr(config, "ENABLE_SELF_LEARNING_LLM") is True
    # 真实联动记录文件仍写入（真实产物保留）
    target = tmp_path / "data/self_engine_center/records/cross_capability_links.json"
    assert target.exists()
    assert calls["args"]["project_id"] == "cross_capability_orchestrator"


def test_execute_learning_write_unconfirmed(tmp_path, monkeypatch):
    from core.cross_capability_orchestrator import CrossCapabilityOrchestrator

    _patch_learning(monkeypatch, return_id="")

    result = CrossCapabilityOrchestrator(tmp_path).engine_upgrade_learning("增强学习", execute=True)

    assert result["upgraded_learning_ability"] is False  # 无落库凭据不得声称升级
    assert result["execution_status"] == "executed_partial"
    assert "未升级" in result["message"]


def test_execute_engine_error_honest_no_crash(tmp_path, monkeypatch):
    import core.self_learning_engine as sle
    from core.cross_capability_orchestrator import CrossCapabilityOrchestrator

    class _Boom:
        def __init__(self, *a, **k):
            raise RuntimeError("boom")

    monkeypatch.setattr(sle, "SelfLearningEngine", _Boom)

    result = CrossCapabilityOrchestrator(tmp_path).engine_upgrade_learning("增强学习", execute=True)

    assert result["upgraded_learning_ability"] is False
    assert result["execution_status"] == "executed_partial"
    err_actions = [a for a in result["executed_actions"] if a.get("ok") is False]
    assert err_actions and "RuntimeError" in err_actions[0]["error"]


def test_solve_problem_execute_real_switch_and_solution(tmp_path, monkeypatch):
    import core.config as config
    from core.cross_capability_orchestrator import CrossCapabilityOrchestrator

    _patch_learning(monkeypatch)
    monkeypatch.setattr(config, "ENABLE_SELF_LEARNING_LLM", False)

    result = CrossCapabilityOrchestrator(tmp_path).solve_problem("小说章节连贯性", execute=True)

    assert result["execution_status"] == "executed"
    assert result["runtime_switches"]["enable_self_learning"] is True  # 真实应用才置真
    assert result["runtime_switches"]["enable_problem_solving_learning"] is False
    assert "真实执行" in result["solution"]
    assert any(a["action"] == "learning_experience_persisted" for a in result["executed_actions"])
    # 结果沉淀真实写入
    updates = tmp_path / "data/self_engine_center/records/problem_solution_learning.json"
    assert updates.exists()
    # 默认模式仍全 False（既有诚实契约）
    default_result = CrossCapabilityOrchestrator(tmp_path).solve_problem("另一问题")
    assert all(value is False for value in default_result["runtime_switches"].values())
    assert "计划" in default_result["solution"] or "尚未执行" in default_result["solution"]


def test_real_callers_pass_execute_true(monkeypatch):
    import core.cross_capability_orchestrator as cco
    import core.self_learning_engine as sle
    from core.self_engine_upgrade_session import SelfEngineUpgradeSession
    from core.writing_capability_max_upgrader import WritingCapabilityMaxUpgrader

    class _StubEngine:
        def save_cross_project_experience(self, **kwargs):
            return "exp-42"

    monkeypatch.setattr(sle, "SelfLearningEngine", _StubEngine)
    seen = []

    class _SpyOrchestrator:
        def __init__(self, project_root):
            self.project_root = project_root

        def engine_upgrade_learning(self, requirement, **kwargs):
            seen.append(kwargs)
            return {"upgraded_learning_ability": False, "reason": "spy"}

    monkeypatch.setattr(cco, "CrossCapabilityOrchestrator", _SpyOrchestrator)

    SelfEngineUpgradeSession(".")._upgrade_learning_ability("需求A")
    WritingCapabilityMaxUpgrader(".").record_cross_capability_link({"focus": "x"})

    assert seen and all(kw.get("execute") is True for kw in seen), "真实升级会话入口必须触发真实执行"
