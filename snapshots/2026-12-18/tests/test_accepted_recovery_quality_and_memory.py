"""accepted 重放补偿与缺失质量证据不得被记为通过。"""
from __future__ import annotations

import hashlib
from types import SimpleNamespace

from core.book_run_adapter import ActiveChainBookAdapter
from core.chapter_accepted_effects import compensate_accepted_chapter
from core.chapter_state_store import ChapterStateStore
from core.projection_fact_rebuild import persist_verified_fact_snapshot


def _accepted(tmp_path, *, quality_status="passed"):
    content = "沈砚秋把芯片放在桌上。林默推门进来。"
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, content)
    running = store.start_run(
        1, expected_version=legacy.version, run_id="run", fencing_token="token",
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="run",
        fencing_token="token", content=content,
    )
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run",
        fencing_token="token", content_hash=candidate.candidate_hash,
        quality_status="passed", score=90,
        disposition="passed", event_id="evt-1",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)
    if quality_status != "passed":
        interrupted = store.load(1)
        interrupted.quality_status = quality_status
        interrupted.score = None
        interrupted.disposition = ""
        store._save_next_version(interrupted)
        accepted = interrupted
    return content, accepted


def _service(tmp_path):
    return SimpleNamespace(
        task_plan={"project_dir": str(tmp_path)},
        publish_accepted_events=lambda *a, **k: None,
        on_accepted=lambda *a, **k: None,
        accepted_side_effects=lambda *a, **k: None,
    )


def test_published_event_replay_still_projects_existing_fact_memory(tmp_path):
    content, accepted = _accepted(tmp_path)
    store = ChapterStateStore(tmp_path)
    effect_key = ActiveChainBookAdapter._accepted_effect_key(store.load(1))
    store.mark_event_published(1, effect_key)
    persist_verified_fact_snapshot(tmp_path, 1, {
        "entities": [{"name": "沈砚秋", "evidence": "沈砚秋把芯片放在桌上。"}],
        "timeline_events": [{
            "event": "林默进门", "evidence": "林默推门进来。",
        }],
    }, verification={"mode": "llm", "semantic_status": "checked"})
    assert compensate_accepted_chapter(_service(tmp_path), 1) is True
    import json
    events = json.loads((tmp_path / "system/timeline.json").read_text(encoding="utf-8"))["events"]
    assert len(events) == 1
    assert events[0]["source_hash"] == accepted.accepted_hash


def test_missing_quality_snapshot_is_not_reported_as_quality_passed(tmp_path):
    _content, accepted = _accepted(tmp_path, quality_status="generating")
    store = ChapterStateStore(tmp_path)
    state = store.load(1)
    state.degraded_reasons = ["accepted_quality_snapshot_missing"]
    store._save_next_version(state)

    adapter = ActiveChainBookAdapter.__new__(ActiveChainBookAdapter)
    adapter.project_dir = tmp_path
    adapter.layout = store.layout
    adapter._accepted_effect_key = lambda _state: "effect-1"
    adapter._read_accepted_content = lambda _store, _state: _content
    adapter._compensate_accepted_recovery = lambda *args: None
    adapter._recover_derived_projections = lambda _chapter: []
    original_recover = store.recover_chapter
    store.recover_chapter = lambda _chapter: {"action": "current"}

    outcome = adapter._recover_accepted_outcome(store, store.load(1), 1)
    store.recover_chapter = original_recover
    assert outcome["accepted"] is True
    assert outcome["quality_passed"] is False
    assert outcome["error_type"] == "quality_recovery_required"
    assert outcome["quality_status"] == "quality_recovery_required"
