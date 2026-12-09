"""两处幽灵字段/方法调用的兼容回归。"""

from __future__ import annotations

from types import SimpleNamespace

from core.ai_controller_creation_compat_mixin import _apc_enhance_quality_pass
from core.chapter_writing_planner import ChapterWritingPlanner


def test_quality_pass_delegate_uses_real_service_method(monkeypatch):
    calls = []

    class _Service:
        def enhance_quality_pass(self, spec, prompt):
            calls.append((spec, prompt))
            return {"title": "增强后"}

    monkeypatch.setattr(
        "core.ai_controller_creation_compat_mixin._creation_service_for",
        lambda owner: _Service(),
    )

    result = _apc_enhance_quality_pass(object(), {"title": "原始"}, "提示词")

    assert result == {"title": "增强后"}
    assert calls == [({"title": "原始"}, "提示词")]


def test_narrative_structure_constraints_use_suggested_phase(monkeypatch):
    class _Structure:
        def suggest_next_phase(self):
            return SimpleNamespace(suggested_phase="climax")

        def get_phase_constraints(self, phase):
            assert phase == "climax"
            return SimpleNamespace(should_do=["推进冲突"], should_avoid=["注水"])

    monkeypatch.setattr(
        "core.narrative_structure_engine.get_narrative_structure_engine",
        lambda: _Structure(),
    )
    planner = object.__new__(ChapterWritingPlanner)
    constraints = []

    def make_constraint(*args):
        return {"args": args}

    planner._ccs_narrative_structure_constraints(constraints, make_constraint)

    assert len(constraints) == 2
    assert "narrative_structure_phase: climax" in constraints[0]["args"]
