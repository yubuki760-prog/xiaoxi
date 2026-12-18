"""结构化向导创建流程：显式数字、大纲分支与确定性指导包隔离。"""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from tests.test_project_creation_service import _service


def _wizard_harness(tmp_path, monkeypatch):
    service, owner = _service()
    project_dir = tmp_path / "wizard-created"
    project_dir.mkdir()
    owner.project_generator = SimpleNamespace(create_novel_project=lambda *_args: {
        "success": True, "project_dir": str(project_dir), "project_id": "proj-wizard",
    })
    owner._context_accumulator = SimpleNamespace(clear=lambda: None)
    owner.event_bus = SimpleNamespace(publish=lambda *_args, **_kwargs: None)
    service.generate_project_plan = lambda *_args: None
    service.post_create_finalize = lambda *_args: None
    service._decide_deep_lore = lambda _spec: (False, [], "flat")
    service._run_deep_lore = lambda *_args: None
    outline_calls = []
    owner._auto_generate_outline = lambda *_args: outline_calls.append("outline") or {
        "action": "outline_generated", "explanation": "大纲已生成",
    }

    class _Manifest:
        def __init__(self, _dir, task_planner=None, log_callback=None):
            del _dir, task_planner, log_callback

        def initialize(self, **_kwargs):
            return {"revision": 1}

    monkeypatch.setattr("core.plan_revision_service.PlanRevisionService", _Manifest)
    monkeypatch.setattr(
        "core.project_guidance_pack.build_guidance_pack",
        lambda prompt, genre_label="", style_keywords=None: {
            "version": "test", "source": "fallback", "frozen": True,
            "user_requests": [prompt], "genre_label": genre_label,
            "style_keywords": list(style_keywords or []),
            "narrative_guidance": "测试用确定性叙事指导",
            "worldview_guidance": "测试用确定性世界观指导",
            "character_guidance": "测试用确定性角色指导",
            "avoid": [], "emphasize": [],
        },
    )
    spec = {
        "title": "向导新书", "genre": "科幻", "main_character": "林远",
        "idea": "一个明确的故事核心", "total_chapters": 12, "total_word_count": 240000,
    }
    return service, owner, project_dir, outline_calls, spec


def test_wizard_honors_explicit_numbers_without_creating_outline(tmp_path, monkeypatch):
    from core.writing_project_creation import create_from_wizard

    service, owner, _project_dir, outline_calls, spec = _wizard_harness(tmp_path, monkeypatch)
    created = create_from_wizard(service, spec, create_outline=False)
    assert created["action"] == "project_created", created
    assert outline_calls == []
    plan = owner.task_planner.saved[-1]
    assert plan["total_chapters"] == 12
    assert plan["total_word_count"] == 240000
    assert plan["_number_sources"]["total_chapters"]["source"] == "user_explicit"
    assert owner._pending_final_spec is None


@pytest.mark.parametrize("mutation, field", [
    ({"total_chapters": -5}, "total_chapters"),
    ({"total_chapters": "很多"}, "total_chapters"),
    ({"total_chapters": 0}, "total_chapters"),
    ({"total_chapters": True}, "total_chapters"),
    ({"total_word_count": -100000}, "total_word_count"),
    ({"words_per_chapter": 0}, "words_per_chapter"),
])
def test_wizard_rejects_invalid_explicit_numbers_before_side_effects(
    tmp_path, monkeypatch, mutation, field,
):
    from core.writing_project_creation import create_from_wizard

    service, owner, _project_dir, outline_calls, spec = _wizard_harness(tmp_path, monkeypatch)
    spec.update(mutation)
    result = create_from_wizard(service, spec, create_outline=True)
    assert result["status"] == "invalid_spec"
    assert field in result["explanation"]
    assert owner.task_planner.saved == []
    assert outline_calls == []


def test_wizard_accepts_numeric_strings_and_blank_optional_numbers(tmp_path, monkeypatch):
    from core.writing_project_creation import create_from_wizard

    service, _owner, _project_dir, _outline_calls, spec = _wizard_harness(tmp_path, monkeypatch)
    spec.update({"total_chapters": "12", "total_word_count": "", "words_per_chapter": None})
    result = create_from_wizard(service, spec, create_outline=False)
    assert result["status"] == "complete"


def test_wizard_keeps_explicit_conflicting_numbers_and_returns_adjudication(
    tmp_path, monkeypatch,
):
    from core.writing_project_creation import create_from_wizard

    service, owner, _project_dir, _outline_calls, spec = _wizard_harness(tmp_path, monkeypatch)
    spec.update({"total_word_count": 500000, "total_chapters": 10, "words_per_chapter": 3000})
    result = create_from_wizard(service, spec, create_outline=False)
    assert result["status"] == "complete"
    plan = owner.task_planner.saved[-1]
    assert plan["total_word_count"] == 500000
    assert plan["total_chapters"] == 10
    assert plan["words_per_chapter"] == 3000
    assert result["numeric_adjudications"]
    assert "参考差" in result["numeric_adjudications"][-1]


def test_wizard_outline_success_and_failure_are_distinct(tmp_path, monkeypatch):
    from core.writing_project_creation import create_from_wizard

    service, owner, project_dir, outline_calls, spec = _wizard_harness(tmp_path, monkeypatch)
    outlined = create_from_wizard(service, {**spec, "title": "第二本"}, create_outline=True)
    assert outlined["action"] == "project_created_and_outline_generated"
    assert outline_calls == ["outline"]

    owner._auto_generate_outline = lambda *_args: {"action": "chat", "error": "模型不可用"}
    failed_outline = create_from_wizard(service, {**spec, "title": "第三本"}, create_outline=True)
    assert failed_outline["action"] == "project_created"
    assert failed_outline["outline_generated"] is False
    assert "模型不可用" in failed_outline["outline_error"]
    assert failed_outline["project_dir"] == str(project_dir)
