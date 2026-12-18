"""Memory-health snapshots must be isolated and safe under concurrent writers."""

from __future__ import annotations

from core.memory_health import MemoryHealth


def test_status_snapshot_does_not_share_nested_coverage_state():
    health = MemoryHealth()
    health.record_coverage_check(
        "vector_memory", missing_count=2, total_expected=5, missing_chapters=[3, 4]
    )

    first = health.get_status()
    first["vector_memory"]["coverage"]["missing_chapters"].append(99)
    first["vector_memory"]["failure_count"] = 1000
    second = health.get_status()

    assert second["vector_memory"]["failure_count"] == 0
    assert second["vector_memory"]["coverage"]["missing_chapters"] == [3, 4]


def test_coverage_uses_deduplicated_chapter_list_and_clamps_count():
    health = MemoryHealth()

    health.record_coverage_check(
        "vector_memory",
        missing_count=8,
        total_expected=5,
        missing_chapters=[1, 2, 2],
    )
    coverage = health.get_status()["vector_memory"]["coverage"]
    assert coverage["coverage_rate"] == 0.6
    assert coverage["missing_count"] == 2
    assert coverage["missing_chapters"] == [1, 2]

    health.record_coverage_check("memory_graph", missing_count=8, total_expected=5)
    graph_coverage = health.get_status()["memory_graph"]["coverage"]
    assert graph_coverage["coverage_rate"] == 0.0
    assert graph_coverage["missing_count"] == 5


def test_status_iteration_tolerates_ring_registration_during_snapshot():
    health = MemoryHealth()
    health._rings["custom_ring"] = health._defaults()
    original_dict = health._rings

    class RegisteringDict(dict):
        def items(self):
            for item in super().items():
                yield item
                if item[0] == "custom_ring" and "late_ring" not in self:
                    self["late_ring"] = health._defaults()

    health._rings = RegisteringDict(original_dict)

    status = health.get_status()

    assert "custom_ring" in status
    assert "late_ring" not in status
