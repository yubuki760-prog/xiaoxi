# -*- coding: utf-8 -*-
"""core/self_patch_gate.py 单元测试 —— 兜底前自我补丁门（TDD 红 → 绿）。

覆盖：L1/L2 落盘合并、P1 受保护拒绝、P2 失败封禁、P7 晋升任务书、P5 账本、fail-safe 不外抛。
依赖注入：policy / receiver / 各路径全部可注入，测试零真实目录副作用。
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.runtime_patch_policy import RuntimePatchPolicy
from core.self_patch_gate import SelfPatchGate


class _FakeReceiver:
    """鸭子类型替身：submit_patch / apply_patch 与 PatchReceiver 同签名子集。"""

    def __init__(self, apply_ok: bool = True) -> None:
        self.submitted: list[tuple] = []
        self.apply_ok = apply_ok

    def submit_patch(self, name, patch_content, **kwargs):
        self.submitted.append((name, patch_content, kwargs))
        return SimpleNamespace(
            patch_id=f"p{len(self.submitted)}",
            status="pending",
            validation=SimpleNamespace(valid=True),
        )

    def apply_patch(self, patch_id, force=False):
        return (self.apply_ok, "ok" if self.apply_ok else "boom")


class _BrokenPolicy:
    def decide(self, sig, *, level):
        raise RuntimeError("policy boom")

    def record_outcome(self, sig, *, success):  # pragma: no cover - 不应被调到
        raise RuntimeError("policy boom")


def _gate(tmp_path, receiver, policy=None):
    return SelfPatchGate(
        policy=policy or RuntimePatchPolicy(),
        receiver=receiver,
        overrides_path=tmp_path / "active_param_overrides.json",
        template_dir=tmp_path / "templates",
        ledger_path=tmp_path / "ledger.jsonl",
        promote_dir=tmp_path / "promote",
    )


def test_l1_param_patch_applies_and_merges_overrides(tmp_path):
    overrides_file = tmp_path / "active_param_overrides.json"
    overrides_file.write_text(json.dumps({"keep": 1}), encoding="utf-8")
    receiver = _FakeReceiver(apply_ok=True)
    gate = _gate(tmp_path, receiver)
    outcome = gate.try_patch(
        "ValueError", "boom",
        {"stage": "generate", "target_file": "core/chapter_generator.py",
         "overrides": {"max_retries": 1}},
    )
    assert outcome.applied is True
    assert outcome.level == "L1_param"
    assert outcome.rule == "P5"
    merged = json.loads(overrides_file.read_text(encoding="utf-8"))
    assert merged == {"keep": 1, "max_retries": 1}
    ledger_lines = (tmp_path / "ledger.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert ledger_lines and json.loads(ledger_lines[-1])["applied"] is True


def test_p1_protected_target_denied_without_submit(tmp_path):
    receiver = _FakeReceiver()
    gate = _gate(tmp_path, receiver)
    outcome = gate.try_patch(
        "ValueError", "boom", {"target_file": "tests/test_a.py", "overrides": {"a": 1}}
    )
    assert outcome.applied is False
    assert outcome.rule == "P1"
    assert receiver.submitted == []


def test_p2_two_failures_ban_signature(tmp_path):
    receiver = _FakeReceiver(apply_ok=False)
    gate = _gate(tmp_path, receiver)
    ctx = {"target_file": "core/chapter_generator.py", "overrides": {"a": 1}}
    first = gate.try_patch("ValueError", "boom", ctx)
    second = gate.try_patch("ValueError", "boom", ctx)
    third = gate.try_patch("ValueError", "boom", ctx)
    assert first.applied is False and second.applied is False
    assert third.applied is False and third.rule == "P2"
    assert len(receiver.submitted) == 2  # 第三次被 P2 拦在提交前


def test_l2_template_used_when_no_direct_overrides(tmp_path):
    tpl_dir = tmp_path / "templates"
    tpl_dir.mkdir()
    (tpl_dir / "ValueError.json").write_text(
        json.dumps({"overrides": {"clamp": "on"}}), encoding="utf-8"
    )
    receiver = _FakeReceiver()
    gate = _gate(tmp_path, receiver)
    outcome = gate.try_patch("ValueError", "boom", {"target_file": "core/x.py"})
    assert outcome.applied is True
    assert outcome.level == "L2_template"
    merged = json.loads((tmp_path / "active_param_overrides.json").read_text(encoding="utf-8"))
    assert merged == {"clamp": "on"}


def test_p7_three_successes_force_promotion(tmp_path):
    receiver = _FakeReceiver(apply_ok=True)
    gate = _gate(tmp_path, receiver)
    ctx = {"target_file": "core/chapter_generator.py", "overrides": {"a": 1}}
    for _ in range(2):
        assert gate.try_patch("ValueError", "boom", ctx).rule == "P5"
    third = gate.try_patch("ValueError", "boom", ctx)
    assert third.applied is True
    assert third.rule == "P7"
    assert third.promote_task and Path(third.promote_task).exists()
    fourth = gate.try_patch("ValueError", "boom", ctx)
    assert fourth.applied is False and fourth.rule == "P7"
    assert len(receiver.submitted) == 3


@pytest.mark.allow_quiet_fallback(reason="本用例验证 fail-safe 留痕路径本身，按 tests/conftest.py 规定的豁免通道标注")
def test_fail_safe_never_raises(tmp_path):
    receiver = _FakeReceiver()
    gate = _gate(tmp_path, receiver, policy=_BrokenPolicy())
    outcome = gate.try_patch("ValueError", "boom", {"overrides": {"a": 1}})
    assert outcome.applied is False
    assert outcome.rule == "F0"


def test_real_json_parse_template_is_valid():
    """真实 L2 模板：合法 JSON + 非空 overrides（_pick_remedy 命中契约）。"""
    import json

    from core.self_patch_gate import TEMPLATE_DIR

    path = TEMPLATE_DIR / "json_parse_failed.json"
    assert path.exists(), "L2 预审模板缺失"
    data = json.loads(path.read_text(encoding="utf-8"))
    assert data.get("error_type") == "json_parse_failed"
    assert isinstance(data.get("overrides"), dict), "缺少 overrides 键则 _pick_remedy 不命中"
    assert data["overrides"], "overrides 为空 dict 则 _pick_remedy 不命中"
