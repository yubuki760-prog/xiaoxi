"""正文重复/篇幅审计：硬重复可定位，合理呼应与短对白不被误杀。"""
from __future__ import annotations

from core.chapter_text_audit import audit_chapter_text, attach_text_audit


def _paragraph(seed: str, length: int = 130) -> str:
    return (seed * (length // len(seed) + 1))[:length]


def test_exact_cross_chapter_paragraph_over_80_chars_is_hard_finding():
    repeated = _paragraph("雨水沿着破旧窗框流进工作台，沈砚秋没有抬头。", 120)
    previous = {1: [repeated, "另一段正常的前文。"]}
    result = audit_chapter_text(
        repeated + "\n\n本章新的行动与决定。", chapter=2, previous_chapters=previous,
    )
    assert result["status"] == "executed"
    assert result["hard_findings"]
    finding = result["hard_findings"][0]
    assert finding["type"] == "cross_chapter_exact_paragraph"
    assert finding["chapter"] == 1 and finding["chars"] >= 80
    assert finding["evidence"]


def test_within_chapter_exact_paragraph_is_hard_finding():
    repeated = _paragraph("她把拆开的录音机重新装好，却发现磁带仍在转动。", 110)
    result = audit_chapter_text(
        repeated + "\n\n" + repeated + "\n\n新的剧情变化。", chapter=1,
    )
    assert any(item["type"] == "within_chapter_duplicate_paragraph" for item in result["hard_findings"])


def test_short_callback_and_intentional_refrain_are_advisory_only():
    callback = "他又想起那句“别回头”。"
    previous = {1: [callback]}
    result = audit_chapter_text(
        callback + "\n\n" + _paragraph("新的场景里，她推开了机房的门。", 1900),
        chapter=2, previous_chapters=previous,
    )
    assert result["hard_findings"] == []
    assert result["advisory_findings"] == []


def test_length_bands_require_action_only_for_severe_outliers():
    short = audit_chapter_text("短章" * 500, chapter=1)  # 1000 非空白字
    assert short["length"]["status"] == "severe_short"
    assert short["length"]["requires_revision"] is True

    ideal = audit_chapter_text("正文" * 1250, chapter=1)  # 2500
    assert ideal["length"]["status"] == "within_target"
    assert ideal["length"]["requires_revision"] is False

    long = audit_chapter_text("正文" * 2200, chapter=1)  # 4400
    assert long["length"]["status"] == "severe_long"
    assert long["length"]["requires_revision"] is True


def test_gateway_rejects_severe_short_real_chapter_despite_high_score(tmp_path):
    from core.chapter_quality_gateway import evaluate_chapter_quality

    plan = {"words_per_chapter": 2500, "project_dir": str(tmp_path)}
    content = "她在雨里检查录音机。" * 60  # 约 660 字
    decision = evaluate_chapter_quality(
        {"score": 85, "passed": True, "coverage": 1.0, "score_basis": "evaluated"},
        {"content": content}, task_plan=plan, chapter=1,
    )
    assert decision.passed is False
    assert any("篇幅" in item for item in decision.mechanical_issues)


def test_attach_text_audit_feeds_gateway_mechanical_issues():
    repeated = _paragraph("同一段被复制的内容必须进入重写反馈。", 100)
    inspection = {"issues": ["原问题"], "passed": False}
    attach_text_audit(inspection, repeated + "\n\n" + repeated, chapter=2, previous_chapters={1: [repeated]})
    assert inspection["text_audit"]["status"] == "executed"
    assert inspection["text_audit"]["hard_findings"]
    assert any("重复" in item for item in inspection["mechanical_issues"])
