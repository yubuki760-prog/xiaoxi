"""剩余节拍统计必须满足总数、必需、可选之间的守恒关系。"""

from __future__ import annotations

from core.narrative_structure_engine import (
    ActBeat,
    BeatCompleteness,
    NarrativeStructureEngine,
    PHASE_EXPOSITION,
)


def _engine_with_three_beats():
    engine = NarrativeStructureEngine.__new__(NarrativeStructureEngine)
    import threading

    engine._lock = threading.RLock()
    engine._beat_definitions = {
        PHASE_EXPOSITION: [
            ActBeat(beat_id="required_done", required=True),
            ActBeat(beat_id="required_todo", required=True),
            ActBeat(beat_id="optional_todo", required=False),
        ]
    }
    engine._beat_completeness = {
        "required_done": BeatCompleteness(beat_id="required_done", completed=True),
        "required_todo": BeatCompleteness(beat_id="required_todo", completed=False),
        "optional_todo": BeatCompleteness(beat_id="optional_todo", completed=False),
    }
    return engine


def test_remaining_required_and_optional_are_disjoint():
    engine = _engine_with_three_beats()

    report = engine.get_remaining_beat_count(up_to_phase=PHASE_EXPOSITION)

    assert report["total_remaining"] == 2
    assert report["required_remaining"] == 1
    assert report["optional_remaining"] == 1
    assert report["required_remaining"] + report["optional_remaining"] == report["total_remaining"]
    assert report["completed_total"] == 1
    assert report["by_phase"][PHASE_EXPOSITION] == {
        "total": 3,
        "completed": 1,
        "remaining": 2,
        "required_remaining": 1,
        "optional_remaining": 1,
    }
