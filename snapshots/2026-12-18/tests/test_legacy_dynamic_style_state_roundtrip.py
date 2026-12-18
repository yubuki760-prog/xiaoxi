"""Dynamic style arc cache must survive JSON persistence and remain usable."""

from __future__ import annotations

import json

from core.dynamic_style_evolution import DynamicStyleEvolution, StyleState


def test_exported_arc_cache_is_json_serializable_and_restored() -> None:
    engine = DynamicStyleEvolution(genre="玄幻", story_type="growth")
    engine.plan_style_arc(total_chapters=30)
    assert engine.get_arc_summary()["status"] == "planned"

    exported = engine.export_state()
    payload = json.loads(json.dumps(exported, ensure_ascii=False))

    restored = DynamicStyleEvolution()
    restored.import_state(payload)

    assert restored.get_arc_summary()["status"] == "planned"
    assert restored.get_arc_summary()["total_directives"] > 0
    directives = restored.get_arc_for_chapter(1)
    assert all(hasattr(item, "target_chapter") for item in directives)
    cached = restored.plan_style_arc(30)
    assert cached == restored.plan_style_arc(30)
    assert restored.get_arc_summary()["total_directives"] == engine.get_arc_summary()["total_directives"]


def test_style_history_roundtrip_preserves_fields() -> None:
    engine = DynamicStyleEvolution()
    engine.style_history = [StyleState(chapter_num=3, dialogue_ratio=0.4, tension_level=0.7)]

    restored = DynamicStyleEvolution()
    restored.import_state(json.loads(json.dumps(engine.export_state())))

    assert restored.style_history[0].chapter_num == 3
    assert restored.style_history[0].dialogue_ratio == 0.4
    assert restored.style_history[0].tension_level == 0.7
