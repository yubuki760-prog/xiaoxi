"""项目级情感事件→叙事阶段张力联动：project_key 校验与档案隔离（GI-20261216-125109-93d02c）。"""
from __future__ import annotations

import json
import threading

from core.narrative_phase_linkage import ProjectPhaseRecordStore, handle_emotion_recorded
from core.narrative_structure_engine import (
    PHASE_RISING_ACTION,
    NarrativeStructureEngine,
    StoryPhaseRecord,
)


def _event(project_key="", chapter_num=5, tension_exit=0.8):
    return {
        "chapter_num": chapter_num,
        "profile": {"tension_exit": tension_exit},
        "project_key": project_key,
    }


def _read_archive(tmp_path):
    path = tmp_path / "system" / "narrative_phase_records.json"
    return json.loads(path.read_text(encoding="utf-8"))


def test_project_emotion_event_updates_project_phase_archive(tmp_path):
    store = ProjectPhaseRecordStore()
    store.record_chapter_phase(str(tmp_path), 5, PHASE_RISING_ACTION, tension_level=0.4)

    result = handle_emotion_recorded(_event(str(tmp_path)), {}, lambda: None, threading.RLock())

    assert result == "project_updated"
    rec = _read_archive(tmp_path)[PHASE_RISING_ACTION]
    assert 5 in rec["chapters_in_phase"]
    assert rec["exit_tension"] == (0.4 + 0.8) / 2


def test_project_event_isolated_from_global_and_other_projects(tmp_path):
    store = ProjectPhaseRecordStore()
    store.record_chapter_phase(str(tmp_path / "a"), 5, PHASE_RISING_ACTION, tension_level=0.4)
    global_records = {
        PHASE_RISING_ACTION: StoryPhaseRecord(
            phase=PHASE_RISING_ACTION, chapters_in_phase=[5], exit_tension=0.4,
        )
    }

    result = handle_emotion_recorded(_event(str(tmp_path / "a")), global_records, lambda: None, threading.RLock())

    assert result == "project_updated"
    assert global_records[PHASE_RISING_ACTION].exit_tension == 0.4
    assert not (tmp_path / "b" / "system" / "narrative_phase_records.json").exists()
    assert not (tmp_path / "global_marker").exists()


def test_global_event_without_project_key_keeps_legacy_path(tmp_path):
    global_records = {
        PHASE_RISING_ACTION: StoryPhaseRecord(
            phase=PHASE_RISING_ACTION, chapters_in_phase=[5], exit_tension=0.4,
        )
    }
    persisted = []
    lock = threading.RLock()

    result = handle_emotion_recorded(_event(""), global_records, lambda: persisted.append(1), lock)

    assert result == "global_updated"
    assert global_records[PHASE_RISING_ACTION].exit_tension == (0.4 + 0.8) / 2
    assert persisted == [1]


def test_event_with_unknown_project_key_is_rejected(tmp_path):
    ghost = tmp_path / "ghost_project"
    global_records = {
        PHASE_RISING_ACTION: StoryPhaseRecord(
            phase=PHASE_RISING_ACTION, chapters_in_phase=[5], exit_tension=0.4,
        )
    }

    result = handle_emotion_recorded(_event(str(ghost)), global_records, lambda: None, threading.RLock())

    assert result == "project_invalid"
    assert not ghost.exists()
    assert global_records[PHASE_RISING_ACTION].exit_tension == 0.4


def test_event_without_matching_phase_does_not_write_archive(tmp_path):
    store = ProjectPhaseRecordStore()
    store.record_chapter_phase(str(tmp_path), 5, PHASE_RISING_ACTION, tension_level=0.4)

    result = handle_emotion_recorded(
        _event(str(tmp_path), chapter_num=99), {}, lambda: None, threading.RLock(),
    )

    assert result == "project_no_phase"
    assert (tmp_path / "system" / "narrative_phase_records.json").is_file()
    assert _read_archive(tmp_path)[PHASE_RISING_ACTION]["exit_tension"] == 0.4


def test_engine_on_emotion_recorded_validates_project_key(tmp_path):
    engine = NarrativeStructureEngine()
    engine._phase_records[PHASE_RISING_ACTION] = StoryPhaseRecord(
        phase=PHASE_RISING_ACTION, chapters_in_phase=[5], exit_tension=0.4,
    )
    persisted = []
    engine._persist_state = lambda: persisted.append(1)
    store = ProjectPhaseRecordStore()
    store.record_chapter_phase(str(tmp_path), 5, PHASE_RISING_ACTION, tension_level=0.4)

    engine._on_emotion_recorded(_event(str(tmp_path)))

    assert engine._phase_records[PHASE_RISING_ACTION].exit_tension == 0.4
    assert persisted == []
    assert _read_archive(tmp_path)[PHASE_RISING_ACTION]["exit_tension"] == (0.4 + 0.8) / 2
