"""P305: valid structured creation settings must render without join/int crashes."""

from __future__ import annotations

from typing import Any

from core.ai_controller_creation_helpers import (
    _merge_minimal_creation_core_details,
    _safe_int,
)


def test_safe_int_rejects_nonfinite_and_oversized_values() -> None:
    assert _safe_int(float("nan"), 100000) == 100000
    assert _safe_int(float("inf"), 100000) == 100000
    assert _safe_int(10**30, 100000) == 100000
    assert _safe_int("5.5万", 0) == 55000


def test_core_details_accept_structured_items_and_scalar_collections() -> None:
    merged: dict[str, Any] = {
        "protagonist_profile": "沉稳",
        "golden_finger": "无",
        "core_conflict": "守诺",
        "power_system": "低武",
        "world_rules": "有代价",
        "factions": [{"name": "门派", "goal": "守护"}],
        "opening_event": "来信",
        "volume_plan": ("第一卷", {"volume": 2}),
        "selling_points": ["悬念", None],
        "avoid_points": {"not": "a list"},
    }

    _merge_minimal_creation_core_details(merged, "玄幻")

    details = merged["core_details"]
    assert len(details) == 11
    assert any("门派" in line for line in details)
    assert any("第一卷；" in line for line in details)
    assert any("avoid_points" not in line for line in details)


def test_full_minimal_defaults_survive_bad_word_counts(monkeypatch: Any) -> None:
    from core.ai_controller_creation_helpers import _merge_minimal_creation_defaults

    monkeypatch.setattr("core.dynamic_genre_adapter.get_dynamic_genre_adapter", lambda: (_ for _ in ()).throw(RuntimeError("offline")))
    monkeypatch.setattr(
        "core.project_creation_quality_enhancer.generate_quality_protagonist_name",
        lambda *_a, **_k: [],
    )
    spec = {"genre": "玄幻", "total_word_count": "bad", "words_per_chapter": None}
    merged = _merge_minimal_creation_defaults(spec, "写一本玄幻小说")

    assert merged["total_word_count"] == 100000
    assert merged["words_per_chapter"] == 2500
    assert merged["core_details"]
