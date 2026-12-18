"""章纲对账覆盖必须真实进入生成器，而不是只留在质检上下文。"""
from __future__ import annotations

import hashlib
import json

from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin


def test_outline_after_gate_prefers_reconciled_plan_view():
    class Generator(ChapterGenerationPipelineMixin):
        def _log(self, *args, **kwargs):
            pass

    generator = Generator()
    reconciled = {"summary": "前章已破门，本章核对编号并反证", "key_scenes": ["核对编号"]}
    generator.task_plan = {"_reconciled_chapter_outlines": {3: reconciled}}
    gate = type("Gate", (), {"action": "proceed", "outline_manager": None})()
    assert generator._ghc_outline_after_gate(gate, "task", 3) == reconciled


def test_real_outline_context_chapters_list_is_reconciled(tmp_path, monkeypatch):
    from core.outline_reconciliation_service import reconcile_gateway_outline

    project = tmp_path / "project"
    chapter_dir = project / "02_章节" / "第002章"
    chapter_dir.mkdir(parents=True)
    previous = "门被猛地撞开了。调查员进入室内。"
    (chapter_dir / "正文.md").write_text(previous, encoding="utf-8")
    actual = hashlib.sha256(previous.encode("utf-8")).hexdigest()
    (chapter_dir / "chapter_002.json").write_text(
        json.dumps({"content_hash": actual}), encoding="utf-8",
    )
    (chapter_dir / "system").mkdir()
    (chapter_dir / "system" / "state.json").write_text(
        json.dumps({"accepted_hash": actual}), encoding="utf-8",
    )
    context = {"chapters": [
        {"chapter_num": 2, "summary": "上一章"},
        {"chapter_num": 3, "summary": "破门并指控", "key_scenes": ["破门"]},
        {"chapter_num": "3.5", "summary": "间章必须保留"},
    ]}

    class Generator:
        def _call_model_with_timeout(self, *args, **kwargs):
            return json.dumps({
                "already_happened": [{"item": "破门", "previous_quote": "门被猛地撞开了。"}],
                "remaining_focus": "调查员核对试剂编号，主角从时间记录中发现新的反证。",
            }, ensure_ascii=False)

    revised, audit = reconcile_gateway_outline(
        context, task_plan={"project_dir": str(project)}, chapter=3, generator=Generator(),
    )
    assert audit["status"] == "reconciled"
    assert revised["chapter_outline"]["summary"].startswith("【前章已发生")
    assert "核对试剂编号" in revised["chapters"][1]["summary"]
    assert revised["chapters"][0]["summary"] == "上一章"
    assert revised["chapters"][2]["summary"] == "间章必须保留"


def test_successful_reconciliation_replaces_single_chapter_arc_beats():
    from core.outline_reconciliation_service import apply_reconciliation_to_arc

    arc = {"summary": "旧章纲", "key_events": ["破门"], "beats": [{"text": "破门"}]}
    context = {"chapter_outline": {"summary": "前章已破门；本章核对编号"}}
    audit = {"status": "reconciled", "covered": [{"item": "破门"}],
             "remaining_items": ["核对试剂编号并发现时间矛盾"]}
    revised = apply_reconciliation_to_arc(arc, context, audit, single_chapter=True)
    assert revised["summary"].startswith("前章已破门")
    assert revised["key_events"] == ["核对试剂编号并发现时间矛盾"]
    assert revised["beats"][0]["text"] == "核对试剂编号并发现时间矛盾"
    assert arc["beats"][0]["text"] == "破门"
    unchanged = apply_reconciliation_to_arc(arc, context, audit, single_chapter=False)
    assert unchanged is arc


def test_generate_plot_arc_single_chapter_reconciles_before_beats(monkeypatch):
    import core.outline_reconciliation_service as service
    from core.plot_arc_generator import PlotArcGenerator

    generator = PlotArcGenerator.__new__(PlotArcGenerator)
    generator.chapter_gen = object()
    generator._log = lambda *args, **kwargs: None
    captured = {}
    monkeypatch.setattr(service, "reconcile_gateway_outline", lambda context, **kwargs: (
        {"chapter_outline": {"chapter_num": 3, "summary": "前章已破门；本章核对编号"}},
        {"status": "reconciled", "covered": [{"item": "破门"}],
         "remaining_items": ["核对编号并发现时间矛盾"]},
    ))

    def fake_continuous(**kwargs):
        captured["arc"] = kwargs["arc_outline"]
        return "正文" * 1200

    generator._generate_continuous_content = fake_continuous
    plan = {"project_dir": "", "chapter_num": 3, "chapter_context": {
        "chapter_outline": {"chapter_num": 3, "summary": "旧：门外出现"},
        "chapters": [{"chapter_num": 3, "summary": "旧：门外出现"}],
    }}
    generator.generate_plot_arc(
        plan,
        {"summary": "破门", "chapter_span": [3, 3], "beats": [{"text": "破门"}]},
        start_chapter_num=3, requested_chapters=None,
    )
    assert captured["arc"]["key_events"] == ["核对编号并发现时间矛盾"]
    assert captured["arc"]["beats"][0]["text"] == "核对编号并发现时间矛盾"
    assert "前章已破门" in plan["chapter_context"]["chapter_outline"]["summary"]
    assert "前章已破门" in plan["chapter_context"]["chapters"][0]["summary"]
    assert "_previous_outline_summary" not in plan["chapter_context"]["chapter_outline"]
