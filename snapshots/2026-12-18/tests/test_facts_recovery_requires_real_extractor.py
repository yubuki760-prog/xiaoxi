"""facts 补偿不得用空抽取或默认 LLM 冒充已重建。"""
from __future__ import annotations

from core.projection_rebuilders import recover_pending_facts


def test_missing_extractor_keeps_pending_without_creating_empty_facts(tmp_path):
    receipt = recover_pending_facts(tmp_path, 1)
    assert receipt["status"] == "pending"
    assert receipt["reason"] == "real_fact_extractor_required"
    assert not (tmp_path / "system" / "projections" / "facts.json").exists()


def test_all_empty_fact_fields_are_failed_not_current(tmp_path):
    from tests.test_projection_rebuilders import _accepted
    from core.projection_fact_rebuild import rebuild_chapter_facts_projection

    _accepted(tmp_path)
    receipt = rebuild_chapter_facts_projection(
        tmp_path, 1, extractor=lambda _content, _chapter: {
            "entities": [], "hooks": [], "scene_updates": [],
            "timeline_events": [], "causality_links": [], "character_entries": [],
        }, verify_mode="t1_only",
    )
    assert receipt["status"] == "failed"
    assert receipt["reason"] == "fact_rebuild_failed"
    assert receipt["error_type"] == "ValueError"


def test_explicit_extractor_is_passed_to_real_rebuilder(tmp_path, monkeypatch):
    import core.projection_fact_rebuild as facts_module

    calls = []

    def extractor(content, chapter):
        calls.append((content, chapter))
        return {"character_entries": []}

    def fake_rebuild(project_dir, chapter, **kwargs):
        return {"target": "facts", "status": "current", **kwargs}

    monkeypatch.setattr(facts_module, "rebuild_chapter_facts_projection", fake_rebuild)
    receipt = recover_pending_facts(tmp_path, 3, extractor=extractor)
    assert receipt["status"] == "current"
    assert receipt["extractor"] is extractor
