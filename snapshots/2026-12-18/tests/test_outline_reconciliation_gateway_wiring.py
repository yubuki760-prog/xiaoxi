"""章纲对账在语义账本、网关隔离与无覆盖回退路径的接线。"""

from __future__ import annotations

from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin


def test_rendered_semantic_ledger_outline_is_refreshed_without_dropping_cards():
    from core.outline_reconciliation_arc_sync import refresh_rendered_outline

    old = 'prefix\n"chapter_outline": [\n{"chapter_num": 3, "summary": "旧门外出现"}\n],\n"相关设定卡片": [{"name": "保留卡"}]\nsuffix'
    synced = [{"chapter_num": 3, "summary": "【本章新进展】核对编号"}]
    updated = refresh_rendered_outline(old, synced)
    assert "旧门外出现" not in updated
    assert "【本章新进展】核对编号" in updated
    assert "保留卡" in updated and "prefix" in updated and "suffix" in updated
    assert refresh_rendered_outline("无大纲边界", synced) == "无大纲边界"


def test_gateway_generate_passes_override_through_plan_quarantine(monkeypatch):
    import core.outline_reconciliation_service as service
    from core.chapter_quality_gateway import ChapterQualityGateway

    reconciled = {"summary": "前章已破门；本章核对编号", "key_scenes": ["核对编号"]}
    monkeypatch.setattr(service, "reconcile_gateway_outline", lambda *a, **k: (
        {"chapter_outline": reconciled}, {"status": "reconciled"},
    ))
    monkeypatch.setattr("core.authoring_meta_quarantine.install_context_quarantine", lambda c: None)
    captured = {}

    class Generator:
        def generate_chapter(self, **kwargs):
            captured.update(kwargs)
            return {"success": True}

    class Controller:
        chapter_generator = Generator()

    gateway = object.__new__(ChapterQualityGateway)
    gateway.controller = Controller()
    gateway.generator = Controller.chapter_generator
    gateway.task_plan = {"task_id": "t", "project_dir": "p"}
    gateway.chapter = 3
    gateway.outline_context = {"chapters": []}
    gateway._outline_loaded = True
    gateway._outline_reconciled = False
    gateway._continuity_guide = lambda: ""
    assert gateway._generate(None)["success"] is True
    assert captured["task_plan"]["_reconciled_chapter_outlines"][3] == reconciled


def test_outline_after_gate_without_override_uses_manager():
    class Generator(ChapterGenerationPipelineMixin):
        def _log(self, *args, **kwargs):
            pass

    class Manager:
        def get_chapter_outline(self, task_id, chapter_num):
            return {"summary": "原章纲"}

    generator = Generator()
    generator.task_plan = {}
    gate = type("Gate", (), {"action": "proceed", "outline_manager": Manager()})()
    assert generator._ghc_outline_after_gate(gate, "task", 3)["summary"] == "原章纲"


def test_generation_prompt_uses_reconciled_outline_in_live_context(monkeypatch):
    import types

    import core.outline_readiness_gate as gate_module

    old_summary = "门外出现便衣调查员，定性其为嫌疑人"
    revised = {
        "chapter_num": 3,
        "summary": "【前章已发生，只写后果】门已被撞开。【本章新进展】核对编号",
        "key_scenes": ["核对编号并发现时间矛盾"],
        "_previous_outline_summary": old_summary,
    }
    rows = [
        {"chapter_num": 2, "summary": "上章"},
        {"chapter_num": 3, "summary": old_summary, "key_scenes": ["旧光柱"]},
        {"chapter_num": 4, "summary": "雨巷潜行"},
    ]
    rendered = '"chapter_outline": ' + __import__("json").dumps(rows, ensure_ascii=False)
    rendered += '\n"相关设定卡片": [{"name": "保留卡"}]'
    context = {"chapter_outline": rows, "world_setting": rendered}
    plan = {"_reconciled_chapter_outlines": {3: revised}}
    gate = types.SimpleNamespace(
        ok=True, action="proceed", diagnostics=[], outline_manager=None,
    )
    monkeypatch.setattr(gate_module, "ensure_outline_ready", lambda **kwargs: gate)

    class Generator(ChapterGenerationPipelineMixin):
        task_plan = plan

        def _log(self, *args, **kwargs):
            pass

        def _safe_load_states(self, task_id):
            return {}, {}, {}

        def _safe_build_context(self, *args):
            return context

    generator = Generator()
    loaded = generator._ghc_load_and_gate("task", 3, plan, object())
    captured = {}

    def build_prompt(**kwargs):
        captured.update(kwargs)
        return "prompt"

    generator._build_chapter_prompt = build_prompt
    ChapterGenerationPipelineMixin._ghc_resolve_base_prompt(
        generator, False, "", 3, plan, loaded["chapter_outline"], loaded["context"], "",
    )
    prompt_context = captured["context"]
    prompt_rows = prompt_context["chapter_outline"]
    current = next(row for row in prompt_rows if row["chapter_num"] == 3)
    assert "核对编号" in current["summary"]
    assert old_summary not in prompt_context["world_setting"]
    assert "雨巷潜行" in prompt_context["world_setting"]
    assert "保留卡" in prompt_context["world_setting"]
    assert "_previous_outline_summary" not in captured["chapter_outline"]
