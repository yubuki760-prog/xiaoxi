"""对账后的结果节拍不能被通用冲突词假判为写透。"""
from __future__ import annotations

import json
from pathlib import Path

from core.beat_result_evidence import required_result_evidence
from core.plot_arc_generator import PlotArcGenerator


def test_real_attempt19_pending_qualification_is_not_fulfilled():
    path = Path("test_output/opening_arc_8ch_20261209/run_018/evidence/model_calls/call_0681.json")
    if not path.exists():
        return
    content = json.loads(path.read_text(encoding="utf-8")).get("content") or ""
    beat = {"text": "调查员正式定性其为非法持有违禁试剂的嫌疑人",
            "reconciled_remaining": True}
    ok, reason = required_result_evidence(beat, content)
    assert ok is False
    assert "结果证据" in reason or "正式结果" in reason

    generator = PlotArcGenerator.__new__(PlotArcGenerator)
    assert generator._beat_fulfilled(beat, content) is False


def test_completed_legal_and_verification_results_pass_anchor_gate():
    legal = {"text": "调查员正式定性其为非法持有嫌疑人", "reconciled_remaining": True}
    assert required_result_evidence(legal, "调查员宣布她涉嫌非法持有违禁试剂并戴上手铐。")[0]

    verify = {"text": "核对试剂编号并发现时间矛盾", "reconciled_remaining": True}
    assert required_result_evidence(verify, "她核对批次编号，发现封存时间与记录不一致。")[0]
    assert not required_result_evidence(verify, "她决定继续调查，随后与对方争吵并离开。")[0]


def test_unfulfilled_reconciled_beat_marks_generation_failure(monkeypatch):
    import core.config as config

    monkeypatch.setattr(config, "_apply_llm_cooldown", lambda *args, **kwargs: None)
    generator = PlotArcGenerator.__new__(PlotArcGenerator)
    generator._log = lambda *args, **kwargs: None
    generator._build_continuation_prompt = lambda **kwargs: "prompt"
    generator._clean_generated_content = lambda text, prompt="": text
    generator._is_content_duplicate = lambda old, new: False
    generator._rewrite_beat_once = lambda *args, **kwargs: ""
    generator._call_llm_for_continuation = lambda *args: (
        "她站在实验台后面，试图拖延时间并等待救援。"
        "门外脚步逼近，她握紧工具，心跳加速，却始终没有听到正式指控。"
    ) * 12
    beat = {"id": "legal", "text": "调查员正式定性其为非法持有嫌疑人",
            "reconciled_remaining": True, "budget": [500, 900]}
    content = generator._generate_by_beats({}, {}, 2500, "", [beat])
    assert content
    assert generator._last_generation_failure == "required_beat_result_missing"


def test_ordinary_beat_is_not_subject_to_reconciled_result_gate():
    beat = {"text": "主角与对手争吵后离开"}
    assert required_result_evidence(beat, "任意正文")[0]
