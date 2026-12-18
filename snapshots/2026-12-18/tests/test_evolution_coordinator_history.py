"""P322: one corrupt coordination-history row must not discard valid later events."""

from __future__ import annotations

import json

from core.evolution_coordinator import EvolutionCoordinator, EvolutionLayer


def _write_db(tmp_path, payload):
    db = tmp_path / "data" / "self_awareness" / "evolution_coordination.json"
    db.parent.mkdir(parents=True)
    db.write_text(json.dumps(payload), encoding="utf-8")


def _event(event_type, layers):
    return {
        "event_type": event_type,
        "description": event_type,
        "involved_layers": layers,
        "resolution": "",
        "timestamp": "2026-12-16T00:00:00",
    }


def test_bad_rows_are_skipped_but_valid_events_survive(tmp_path):
    _write_db(tmp_path, {
        "coordination_history": [
            None,
            "bad",
            _event("unknown-layer", ["meta", "not-a-layer"]),
            _event("bad-layers-type", "meta"),
            _event("valid", ["meta", "strategy"]),
        ],
        "conflict_history": [{"type": "x"}, "bad"],
    })

    coordinator = EvolutionCoordinator(tmp_path, publisher=False)

    assert [event.event_type for event in coordinator._coordination_history] == ["valid"]
    assert coordinator._coordination_history[0].involved_layers == [
        EvolutionLayer.META, EvolutionLayer.STRATEGY,
    ]
    assert coordinator._conflict_history == [{"type": "x"}]


def test_non_mapping_database_starts_empty(tmp_path):
    _write_db(tmp_path, [])

    coordinator = EvolutionCoordinator(tmp_path, publisher=False)

    assert coordinator._coordination_history == []
    assert coordinator._conflict_history == []


def test_non_list_history_starts_empty(tmp_path):
    _write_db(tmp_path, {"coordination_history": {"event": "bad"}, "conflict_history": 7})

    coordinator = EvolutionCoordinator(tmp_path, publisher=False)

    assert coordinator._coordination_history == []
    assert coordinator._conflict_history == []
