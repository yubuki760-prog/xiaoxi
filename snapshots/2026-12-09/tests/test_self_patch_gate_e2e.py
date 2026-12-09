"""自我补丁门端到端测试 —— 真实全链路行为实证（非代码存在性检查）。

设计文档：docs/superpowers/specs/2026-10-12-自我补丁门-design.md
链路：PatchOrchestrator.handle_failure → SelfPatchGate.try_patch → RuntimePatchPolicy(P1-P7)
      → PatchReceiver.submit_patch/apply_patch（真实验证/备份/落盘）→ overrides 落盘 → 账本留痕 → 重试指令。

E2E 纪律：
- 全链路用**真实组件**（真实 PatchReceiver / RuntimePatchPolicy / SelfPatchGate / PatchOrchestrator），
  不用鸭子替身；唯一注入是「故障注入」与目录隔离。
- 所有落点（补丁目录/注册表/备份/日志 + overrides/账本/晋升任务）隔离到 tmp_path，不污染真实全局存储。
- 正负路径都要测：L1/L2 补丁生效、合并语义、P5 无药、L5 高风险绕行、setting/state 绕行、
  P2 封禁、P7 晋升、F0 fail-safe。
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

import core.patch_receiver as patch_receiver_mod
from core.patch_orchestrator import PatchContext, PatchOrchestrator
from core.patch_receiver import PatchReceiver, PatchStatus
from core.runtime_patch_policy import RuntimePatchPolicy
from core.self_patch_gate import SelfPatchGate


@pytest.fixture()
def real_stack(tmp_path, monkeypatch):
    """真实全链路栈（无替身）+ 全落点隔离到 tmp_path。"""
    receiver_dir = tmp_path / "patch_receiver"
    monkeypatch.setattr(patch_receiver_mod, "PATCH_RECEIVER_DIR", receiver_dir)
    monkeypatch.setattr(patch_receiver_mod, "PATCH_REGISTRY_FILE", receiver_dir / "patch_registry.json")
    monkeypatch.setattr(patch_receiver_mod, "PATCH_BACKUP_DIR", receiver_dir / "backups")
    monkeypatch.setattr(patch_receiver_mod, "PATCH_LOG_FILE", receiver_dir / "patch_log.jsonl")

    receiver = PatchReceiver()  # 真实构造：mkdir + 注册表加载/持久化
    policy = RuntimePatchPolicy()
    template_dir = tmp_path / "templates"
    template_dir.mkdir()
    promote_dir = tmp_path / "promote"
    ledger_path = receiver_dir / "self_patch_ledger.jsonl"
    overrides_path = receiver_dir / "active_param_overrides.json"
    gate = SelfPatchGate(
        policy=policy,
        receiver=receiver,
        overrides_path=overrides_path,
        template_dir=template_dir,
        ledger_path=ledger_path,
        promote_dir=promote_dir,
    )
    orch = PatchOrchestrator(log_callback=None, self_patch_gate=gate)
    proj = tmp_path / "proj"
    proj.mkdir()
    return SimpleNamespace(
        tmp=tmp_path,
        orch=orch,
        gate=gate,
        policy=policy,
        receiver=receiver,
        overrides_path=overrides_path,
        template_dir=template_dir,
        ledger_path=ledger_path,
        promote_dir=promote_dir,
        backup_dir=receiver_dir / "backups",
        proj=proj,
    )


def _ctx(
    stack,
    *,
    error_type: str = "json_parse_failed",
    error_message: str = "JSON 解析失败：Expecting value",
    stage: str = "chapter_generation",
    risk_level: str = "low",
    overrides: dict | None = None,
    target_file: Path | None = None,
) -> PatchContext:
    payload: dict = {"target_file": str(target_file or stack.overrides_path)}
    if overrides is not None:
        payload["overrides"] = dict(overrides)
    return PatchContext(
        stage=stage,
        event="generation_failed",
        project_dir=str(stack.proj),
        task_id="t1",
        error_type=error_type,
        error_message=error_message,
        risk_level=risk_level,
        payload=payload,
    )


def _ledger_rows(stack) -> list[dict]:
    if not stack.ledger_path.is_file():
        return []
    lines = stack.ledger_path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


# ----------------------------------------------------------------------
# 正路径：补丁真实生效
# ----------------------------------------------------------------------
def test_e2e_l1_param_full_chain(real_stack):
    """L1 参数级：报错 → 门决策 → 真实 PatchReceiver 验证/应用 → overrides 落盘 → 记账 → 指挥重试。"""
    stack = real_stack
    result = stack.orch.handle_failure(
        _ctx(stack, overrides={"strict_json": False, "use_json_repair": True})
    )
    # ① 编排器出口：进兜底前换成了「补丁生效后重试」
    assert result.success is True
    assert result.action == "self_patch_applied_retry"
    assert result.patch_type == "config_patch"
    assert result.safe_to_continue is True
    assert result.retry_allowed is True
    assert result.patch_id
    assert result.instructions == {
        "source": "self_patch_gate",
        "level": "L1_param",
        "rule": "P5",
        "promote_task": "",
    }
    # ② 临时补丁真实落盘（不是内存里说说）
    saved = json.loads(stack.overrides_path.read_text(encoding="utf-8"))
    assert saved == {"strict_json": False, "use_json_repair": True}
    # ③ 真实 PatchReceiver 状态机走完：entry 已应用
    #    （首次补丁目标文件本不存在、无原文可备；备份语义见 merge 用例）
    entry = stack.receiver.get_patch(result.patch_id)
    assert entry is not None
    assert entry.status in ("applied", PatchStatus.APPLIED)
    # ④ 账本留痕（P5 常规记账口径）
    rows = _ledger_rows(stack)
    assert len(rows) == 1
    assert rows[0]["applied"] is True
    assert rows[0]["level"] == "L1_param"
    assert rows[0]["rule"] == "P5"
    assert rows[0]["patch_id"] == result.patch_id


def test_e2e_l2_template_full_chain(real_stack):
    """L2 预审模板：ctx 不给参数 → 从预审模板取 overrides → 全链路补丁生效。"""
    stack = real_stack
    (stack.template_dir / "json_parse_failed.json").write_text(
        json.dumps({"overrides": {"use_json_repair": True}}), encoding="utf-8"
    )
    result = stack.orch.handle_failure(_ctx(stack))
    assert result.action == "self_patch_applied_retry"
    assert result.instructions["source"] == "self_patch_gate"
    assert result.instructions["level"] == "L2_template"
    saved = json.loads(stack.overrides_path.read_text(encoding="utf-8"))
    assert saved == {"use_json_repair": True}
    rows = _ledger_rows(stack)
    assert rows and rows[0]["applied"] is True and rows[0]["level"] == "L2_template"


def test_e2e_overrides_merge_with_existing(real_stack):
    """apply_patch 是整文件覆盖，门必须先读后并：旧 overrides 不丢，新值合入。"""
    stack = real_stack
    stack.overrides_path.write_text(json.dumps({"keep_me": 1}), encoding="utf-8")
    result = stack.orch.handle_failure(_ctx(stack, overrides={"strict_json": False}))
    assert result.action == "self_patch_applied_retry"
    saved = json.loads(stack.overrides_path.read_text(encoding="utf-8"))
    assert saved == {"keep_me": 1, "strict_json": False}
    # 原文件被覆盖前必须留下备份（apply_patch 备份语义）
    assert list(stack.backup_dir.glob("*.bak")), "覆盖已存在原文前必须备份"


# ----------------------------------------------------------------------
# 负路径：不进兜底前补丁门 / 补丁门拒补
# ----------------------------------------------------------------------
def test_e2e_no_remedy_uses_original_classify(real_stack):
    """P5 无药（无 L1 参数、无 L2 模板）：门拒补，走改造前的原分类路径，不劣于现状。"""
    stack = real_stack
    result = stack.orch.handle_failure(
        _ctx(stack, error_type="content_too_short", error_message="章节内容过短")
    )
    assert result.action == "retry_with_patch"  # 原 _classify 路径
    assert result.instructions.get("source") != "self_patch_gate"
    assert not stack.overrides_path.exists()
    rows = _ledger_rows(stack)
    assert len(rows) == 1
    assert rows[0]["applied"] is False
    assert rows[0]["rule"] == "P5"


def test_e2e_high_risk_stops_and_preserves(real_stack):
    """L5 高风险（HIGH_RISK_TYPES）：不进补丁门，安全停机保全，不得留补丁账。"""
    stack = real_stack
    result = stack.orch.handle_failure(
        _ctx(
            stack,
            error_type="state_unrecoverable",
            error_message="状态不可恢复",
            overrides={"x": 1},
        )
    )
    assert result.action == "stop_and_preserve"
    assert result.patch_type == "safety_stop"
    assert result.safe_to_continue is False
    assert result.retry_allowed is False
    assert not stack.ledger_path.exists(), "L5 高风险不进补丁门，不得留补丁账"
    assert not stack.overrides_path.exists()


def test_e2e_setting_stage_keeps_deterministic_repair(real_stack):
    """setting_* 阶段有专用确定性修复，不进补丁门（不重复两套修复）。"""
    stack = real_stack
    result = stack.orch.handle_failure(
        _ctx(
            stack,
            stage="setting_extraction",
            error_type="json_parse_failed",
            overrides={"x": 1},
        )
    )
    assert result.action == "apply_deterministic_repair"
    assert not stack.ledger_path.exists()
    assert not stack.overrides_path.exists()


def test_e2e_p2_ban_after_repeated_apply_failures(real_stack, tmp_path):
    """P2 封禁：同签名补丁连续应用失败 2 次 → 封禁，第三次被策略直接拒绝，走原路径。"""
    stack = real_stack
    # 真实 I/O 故障：补丁目标本身是个目录 → open 写入必败（父目录缺失挡不住 apply，
    # 因为 apply_patch 写前会建父目录；让目标成目录才是真实不可写）
    blocked = tmp_path / "blocked_target"
    blocked.mkdir()
    gate = SelfPatchGate(
        policy=stack.policy,
        receiver=stack.receiver,
        overrides_path=blocked,
        template_dir=stack.template_dir,
        ledger_path=stack.ledger_path,
        promote_dir=stack.promote_dir,
    )
    orch = PatchOrchestrator(log_callback=None, self_patch_gate=gate)
    msg = "JSON 解析失败：Expecting value"
    for _ in range(2):
        result = orch.handle_failure(_ctx(stack, error_message=msg, overrides={"strict_json": False}))
        assert result.action == "apply_deterministic_repair"  # 应用失败 → 门不放行重试 → 原路径
    result3 = orch.handle_failure(_ctx(stack, error_message=msg, overrides={"strict_json": False}))
    assert result3.action == "apply_deterministic_repair"
    rows = _ledger_rows(stack)
    assert [row["rule"] for row in rows] == ["P5", "P2", "P2"]
    assert all(row["applied"] is False for row in rows)
    assert blocked.is_dir() and not any(blocked.iterdir()), "补丁从未落盘"


def test_e2e_p7_promote_after_three_successes(real_stack):
    """P7 晋升：同签名补丁成功 3 次 → 临时补丁封禁 + 落晋升任务书催永久修复。"""
    stack = real_stack
    msg = "JSON 解析失败：Expecting value"
    results = [
        stack.orch.handle_failure(_ctx(stack, error_message=msg, overrides={"use_json_repair": True}))
        for _ in range(3)
    ]
    assert all(r.action == "self_patch_applied_retry" for r in results)
    assert results[0].instructions["rule"] == "P5"
    assert results[1].instructions["rule"] == "P5"
    assert results[2].instructions["rule"] == "P7"
    promote_task = results[2].instructions["promote_task"]
    assert promote_task
    promote_path = Path(promote_task)
    assert promote_path.is_file()
    text = promote_path.read_text(encoding="utf-8")
    assert "P7" in text and "永久修复" in text and "run_regression_gate" in text
    rows = _ledger_rows(stack)
    assert [row["rule"] for row in rows] == ["P5", "P5", "P7"]
    assert all(row["applied"] is True for row in rows)


@pytest.mark.allow_quiet_fallback(reason="E2E 故障注入：验证 try_patch 异常收敛为 F0 且主流程无感回退")
def test_e2e_failsafe_f0_when_receiver_explodes(real_stack, monkeypatch):
    """F0 fail-safe：下游爆炸也不拖垮主流程，收敛为 F0 留痕 + 回退原路径（不劣于现状）。"""
    stack = real_stack

    def _boom(*_args, **_kwargs):
        raise RuntimeError("注入故障：补丁接收器不可用")

    monkeypatch.setattr(stack.receiver, "apply_patch", _boom)
    result = stack.orch.handle_failure(_ctx(stack, overrides={"strict_json": False}))
    # 主流程必须照常拿到可用结果（原分类路径兜住）
    assert result.success is True
    assert result.action == "apply_deterministic_repair"
    rows = _ledger_rows(stack)
    assert len(rows) == 1
    assert rows[0]["rule"] == "F0"
    assert rows[0]["applied"] is False
    assert "注入故障" in rows[0]["reason"]
