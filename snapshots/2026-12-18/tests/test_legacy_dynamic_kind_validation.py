"""Dynamic kind IDs and lifecycle evidence must remain valid after normalization."""

from __future__ import annotations

from core import dynamic_kind_registry as reg


def test_punctuation_only_name_is_rejected_before_append():
    registry = reg.default_registry()

    result = reg.propose_kind(registry, "!!!", "character_entry", chapter=3)

    assert result["status"] == "rejected"
    assert result["reason"] == "invalid_name"
    assert registry["kinds"] == []


def test_aliases_are_deduplicated_while_preserving_order():
    aliases = reg._normalize_aliases(["资源 争夺", "资源_争夺", "其他"])

    assert aliases == ["资源_争夺", "其他"]


def test_evidence_chapters_are_deduplicated():
    kind = reg._normalize_kind({
        "kind_id": "resource_conflict",
        "display_name": "资源争夺",
        "parent": "character_entry",
        "evidence_chapters": [3, 3, 4, 4, 5],
    })

    assert kind is not None
    assert kind["evidence_chapters"] == [3, 4, 5]
    assert kind["status"] == "candidate"
