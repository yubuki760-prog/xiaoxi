# -*- coding: utf-8 -*-
"""RuntimePatchPolicy P1-P7 纪律代码化测试。"""
from __future__ import annotations

from core.runtime_patch_policy import (
    MAX_FAILURES_PER_SIGNATURE,
    SESSION_MAX_PATCHES,
    ErrorSignature,
    PatchLevel,
    PolicyVerdict,
    RuntimePatchPolicy,
)


def _sig(name: str = "ValueError", target: str = "core/chapter_generator.py") -> ErrorSignature:
    return ErrorSignature.from_fields(name, "boom", stage="generate", target_file=target)


def test_p1_protected_target_denied():
    policy = RuntimePatchPolicy()
    decision = policy.decide(_sig(target="tests/test_a.py"), level=PatchLevel.L1_PARAM)
    assert decision.verdict == PolicyVerdict.DENY
    assert decision.rule == "P1"


def test_p2_two_failures_ban_signature():
    policy = RuntimePatchPolicy()
    sig = _sig()
    for _ in range(MAX_FAILURES_PER_SIGNATURE):
        assert policy.decide(sig, level=PatchLevel.L1_PARAM).verdict == PolicyVerdict.ALLOW
        assert policy.record_outcome(sig, success=False).verdict == PolicyVerdict.ALLOW
    decision = policy.decide(sig, level=PatchLevel.L1_PARAM)
    assert decision.verdict == PolicyVerdict.DENY
    assert decision.rule == "P2"


def test_p3_circuit_opens_after_high_failure_rate():
    policy = RuntimePatchPolicy()
    for i in range(20):
        sig = _sig(f"Err{i}")
        policy.decide(sig, level=PatchLevel.L1_PARAM)
        policy.record_outcome(sig, success=False)
    decision = policy.decide(_sig("ErrX"), level=PatchLevel.L1_PARAM)
    assert decision.verdict == PolicyVerdict.DENY
    assert decision.rule == "P3"


def test_p6_session_ttl_expiry():
    clock = {"t": 1000.0}
    policy = RuntimePatchPolicy(now_fn=lambda: clock["t"])
    assert policy.decide(_sig(), level=PatchLevel.L1_PARAM).verdict == PolicyVerdict.ALLOW
    clock["t"] += 31 * 60
    decision = policy.decide(_sig("Err2"), level=PatchLevel.L1_PARAM)
    assert decision.verdict == PolicyVerdict.DENY
    assert decision.rule == "P6"


def test_p6_session_count_cap():
    policy = RuntimePatchPolicy()
    for i in range(SESSION_MAX_PATCHES):
        assert policy.decide(_sig(f"E{i}"), level=PatchLevel.L1_PARAM).verdict == PolicyVerdict.ALLOW
    decision = policy.decide(_sig("Elast"), level=PatchLevel.L1_PARAM)
    assert decision.verdict == PolicyVerdict.DENY
    assert decision.rule == "P6"


def test_p7_three_successes_force_promotion_and_ban():
    policy = RuntimePatchPolicy()
    sig = _sig()
    last = None
    for _ in range(3):
        assert policy.decide(sig, level=PatchLevel.L1_PARAM).verdict == PolicyVerdict.ALLOW
        last = policy.record_outcome(sig, success=True)
    assert last.rule == "P7"
    decision = policy.decide(sig, level=PatchLevel.L1_PARAM)
    assert decision.verdict == PolicyVerdict.DENY
    assert decision.rule == "P7"


def test_signature_key_normalizes_message():
    a = ErrorSignature.from_fields("ValueError", "bad\nvalue", stage="s")
    b = ErrorSignature.from_fields("ValueError", "bad value", stage="s")
    assert a.key == b.key
