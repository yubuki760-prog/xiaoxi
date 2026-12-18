"""自我补丁门接线测试：PatchOrchestrator.handle_failure 兜底前拦截（fail-safe，不劣于现状）。"""
from core.patch_orchestrator import PatchContext, PatchOrchestrator
from core.self_patch_gate import PatchOutcome


class _FakeGate:
    def __init__(self, outcome=None, raise_exc=None):
        self.calls = []
        self._outcome = outcome
        self._raise = raise_exc

    def try_patch(self, error_type, error_message, ctx=None):
        self.calls.append((error_type, error_message, ctx))
        if self._raise is not None:
            raise self._raise
        return self._outcome


def _ctx(tmp_path, **kw):
    base = dict(
        stage="generation",
        event="chapter_generate_failed",
        project_dir=str(tmp_path),
        task_id="t1",
        project_id="p1",
        chapter_num=1,
        error_type="json_parse_failed",
        error_message="Expecting value: line 1 column 1 (char 0)",
        payload={},
        attempt=1,
        max_attempts=3,
        risk_level="normal",
        source="test",
    )
    base.update(kw)
    return PatchContext(**base)


def test_gate_applied_returns_retry_result(tmp_path):
    """补丁生效 → 返回 retry_allowed=True 的结果，主任务重试。"""
    gate = _FakeGate(outcome=PatchOutcome(applied=True, level="L1_param", patch_id="p1", rule="P5"))
    orch = PatchOrchestrator(log_callback=lambda msg, level="INFO": None, self_patch_gate=gate)
    res = orch.handle_failure(_ctx(tmp_path))
    assert res.action == "self_patch_applied_retry"
    assert res.success is True and res.retry_allowed is True
    assert res.instructions.get("level") == "L1_param"
    assert len(gate.calls) == 1


def test_gate_not_applied_falls_to_original_path(tmp_path):
    """补丁被拒/无补丁可打 → 原路径继续（结果不是自我补丁门短路）。"""
    gate = _FakeGate(outcome=PatchOutcome(applied=False, rule="P2", reason="banned"))
    orch = PatchOrchestrator(log_callback=lambda msg, level="INFO": None, self_patch_gate=gate)
    res = orch.handle_failure(_ctx(tmp_path))
    assert res.action != "self_patch_applied_retry"
    assert gate.calls, "补丁门应被调用过"


def test_high_risk_skips_gate(tmp_path):
    """L5 高风险 → 不进补丁门，直接原路径。"""
    gate = _FakeGate(outcome=PatchOutcome(applied=True, level="L1_param", patch_id="p1"))
    orch = PatchOrchestrator(log_callback=lambda msg, level="INFO": None, self_patch_gate=gate)
    res = orch.handle_failure(_ctx(tmp_path, risk_level="high"))
    assert gate.calls == []
    assert res.action != "self_patch_applied_retry"


def test_gate_exception_fail_safe(tmp_path):
    """补丁门抛异常 → fail-safe 回原路径，绝不拖垮主流程。"""
    gate = _FakeGate(raise_exc=RuntimeError("boom"))
    orch = PatchOrchestrator(log_callback=lambda msg, level="INFO": None, self_patch_gate=gate)
    res = orch.handle_failure(_ctx(tmp_path))
    assert res.action != "self_patch_applied_retry"
