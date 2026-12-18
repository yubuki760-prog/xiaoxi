"""高光导演与当前任务计划增强链路的接线回归。"""
from __future__ import annotations

from types import SimpleNamespace

from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin


class _Director:
    last_call = None

    def __init__(self, log_callback=None):
        pass

    def analyze_and_direct(self, *args, **kwargs):
        type(self).last_call = (args, kwargs)
        return "导演指令"


def test_pipeline_passes_task_plan_to_highlight_director(monkeypatch):
    import core.highlight_director as director_module

    monkeypatch.setattr(director_module, "HighlightDirector", _Director)
    pipeline = object.__new__(ChapterGenerationPipelineMixin)
    pipeline._log = lambda *args, **kwargs: None
    blocks = []
    plan = {"project_dir": "project", "setting_ledger": {"surface_settings": []}}

    result = pipeline._ghc_append_highlight_directive(
        blocks, 3, [{"depth_requirement": "high"}],
        {"previous_context": "前情"}, plan,
    )

    assert result == "导演指令"
    assert blocks == ["导演指令"]
    args, kwargs = _Director.last_call
    assert args == (3, [{"depth_requirement": "high"}], "前情")
    assert kwargs.get("task_plan") is plan


def _capture_director_prompt(monkeypatch, fusion):
    import core.highlight_director as director_module

    captured = []
    monkeypatch.setattr(
        "core.dynamic_worldview_engine.get_dynamic_worldview_engine",
        lambda log_callback=None: SimpleNamespace(infer_worldview=lambda plan: fusion),
    )
    monkeypatch.setattr(
        "core.research_knowledge_bridge.get_director_knowledge", lambda plan: "",
    )

    def fake_call(messages, options=None):
        captured.append(messages[0]["content"])
        return {"content": '{"tension_arc": "压抑到爆发"}'}

    monkeypatch.setattr(director_module, "call_ollama_safe", fake_call)
    director = director_module.HighlightDirector(log_callback=lambda *a, **k: None)
    result = director.analyze_and_direct(
        3, [{"beat_id": "b1", "action": "对峙", "depth_requirement": "high"}],
        "前情", {"genre": "悬疑", "rules": ["不得提前暴露真凶"]},
    )
    assert result
    return captured[0]


def test_director_prompt_includes_actual_narrative_constraints(monkeypatch):
    fusion = SimpleNamespace(narrative_constraints=["不得提前暴露真凶", "线索须前后呼应"])
    prompt = _capture_director_prompt(monkeypatch, fusion)

    assert "【世界观背景（V8.0 动态推理）】" in prompt
    assert "- 不得提前暴露真凶" in prompt
    assert "- 线索须前后呼应" in prompt


def test_director_prompt_keeps_legacy_components_and_fusion_rules(monkeypatch):
    component = SimpleNamespace(
        name="势力", description="宗门对立", narrative_implications=["不得轻易和解"],
    )
    fusion = SimpleNamespace(components=[component], fusion_rules=["因果闭环"])
    prompt = _capture_director_prompt(monkeypatch, fusion)

    assert "- 势力: 宗门对立（叙事影响: 不得轻易和解）" in prompt
    assert "【世界观融合规则】" in prompt
    assert "- 因果闭环" in prompt
