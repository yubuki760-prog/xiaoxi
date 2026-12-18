"""accepted 时复用已核验 facts，并幂等同步全局时间线/角色记忆。"""
from __future__ import annotations

import json
from types import SimpleNamespace

from core.chapter_accepted_effects import accepted_side_effects
from core.chapter_state_store import ChapterStateStore
from core.memory_projection_rebuild import project_verified_fact_memory
from core.projection_fact_rebuild import persist_verified_fact_snapshot


def _accepted(tmp_path):
    content = "沈砚秋把芯片放在桌上。林默推门进来，说三个月前的失踪探员留有证词。"
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, content)
    state = store.start_run(
        1, expected_version=legacy.version, run_id="run", fencing_token="token",
        lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=state.version, run_id="run", fencing_token=state.fencing_token,
        content=content,
    )
    committed = store.commit_candidate(
        1, expected_version=candidate.version, run_id="run",
        fencing_token=state.fencing_token, content_hash=__import__("hashlib").sha256(
            content.encode("utf-8")).hexdigest(),
        quality_status="passed", score=90, disposition="passed", event_id="event-1",
    )
    store.install_projections(1, content_hash=committed.accepted_hash)
    return content, committed.accepted_hash


def _facts():
    return {
        "entities": [{"name": "沈砚秋", "evidence": "沈砚秋把芯片放在桌上。"}],
        "timeline_events": [{
            "event": "林默带来失踪探员留有证词的消息",
            "time_anchor": "当夜", "evidence": "林默推门进来，说三个月前的失踪探员留有证词。",
        }],
        "hooks": [],
    }


def test_persist_verified_snapshot_reuses_pipeline_metadata(tmp_path):
    _content, accepted_hash = _accepted(tmp_path)
    before_version = ChapterStateStore(tmp_path).load(1).version
    receipt = persist_verified_fact_snapshot(
        tmp_path, 1, _facts(), rejected=[{"stage": "t2"}],
        verification={"mode": "llm", "semantic_status": "checked"},
    )
    assert receipt["status"] == "current"
    assert receipt["semantic_status"] == "checked"
    snapshot = json.loads((
        tmp_path / "02_章节/第001章/system/projections/facts.json"
    ).read_text(encoding="utf-8"))
    assert snapshot["accepted_hash"] == accepted_hash
    assert snapshot["verification"] == {"mode": "llm", "semantic_status": "checked"}
    assert snapshot["rejected"] == [{"stage": "t2"}]
    state = ChapterStateStore(tmp_path).load(1)
    assert state.version == before_version + 1
    fact_item = next(item for item in state.derived_invalidations if item["target"] == "facts")
    assert fact_item["semantic_verified"] is True


def test_project_verified_fact_memory_is_idempotent_and_preserves_other_events(tmp_path):
    content, accepted_hash = _accepted(tmp_path)
    persist_verified_fact_snapshot(
        tmp_path, 1, _facts(), rejected=[],
        verification={"mode": "llm", "semantic_status": "checked"},
    )
    timeline_path = tmp_path / "system/timeline.json"
    timeline_path.parent.mkdir(parents=True, exist_ok=True)
    timeline_path.write_text(json.dumps({
        "version": "2.0", "events": [{"event_id": "manual-1", "chapter": 9, "event": "人工事件"}],
    }), encoding="utf-8")

    first = project_verified_fact_memory(tmp_path, 1)
    second = project_verified_fact_memory(tmp_path, 1)
    assert first["timeline"]["status"] == "current"
    assert second["timeline"]["count"] == 1
    events = json.loads(timeline_path.read_text(encoding="utf-8"))["events"]
    assert len(events) == 2
    assert {event["event_id"] for event in events} == {"manual-1", "ch001-e0001"}
    projected = next(event for event in events if event["event_id"] == "ch001-e0001")
    assert projected["chapter"] == 1
    assert projected["source_hash"] == accepted_hash
    assert projected["evidence"] in content


def test_recover_accepted_candidate_ready_restores_current_projection(tmp_path):
    _content, accepted_hash = _accepted(tmp_path)
    store = ChapterStateStore(tmp_path)
    state = store.load(1)
    state.projection_status = "candidate_ready"
    store._save_next_version(state)
    result = store.recover_chapter(1)
    assert result["action"] == "current"
    recovered = store.load(1)
    assert recovered.projection_status == "current"
    assert recovered.projection_hash == accepted_hash


def test_snapshot_reader_rejects_hash_not_matching_current_accepted(tmp_path):
    _content, accepted_hash = _accepted(tmp_path)
    receipt = persist_verified_fact_snapshot(
        tmp_path, 1, _facts(), verification={"mode": "llm", "semantic_status": "checked"},
    )
    assert receipt["status"] == "current"
    path = receipt["snapshot_path"]
    from core.projection_fact_rebuild import load_fact_snapshot

    store = ChapterStateStore(tmp_path)
    assert load_fact_snapshot(path, expected_accepted_hash=accepted_hash)
    try:
        load_fact_snapshot(path, expected_accepted_hash="old-hash")
    except ValueError as exc:
        assert "accepted_hash_mismatch" in str(exc)
    else:
        raise AssertionError("旧 hash 快照不得注入当前前文")


def test_unified_result_filters_rejected_character_entries():
    from core.chapter_generation_pipeline_mixin import ChapterGenerationPipelineMixin

    rejected = {"character": "沈砚秋", "content": "无证据身份推断"}
    kept = {"character": "沈砚秋", "content": "她把芯片放在桌上"}
    facts = {"character_entries": [rejected, kept], "entities": [], "hooks": []}
    refs = {
        "entity": {}, "entry": {"kept-hash": kept},
        "fact": {}, "scalar": {},
    }
    result = ChapterGenerationPipelineMixin._ghc_build_unified_result(
        facts, refs, {"character_entry": {"kept-hash"}}, {"mode": "llm", "rejected": []},
    )
    assert result["facts"]["character_entries"] == [kept]


def test_accepted_side_effects_uses_generation_facts_without_reextraction(tmp_path):
    _content, _accepted_hash = _accepted(tmp_path)
    service = SimpleNamespace(
        task_plan={"project_dir": str(tmp_path)},
        publish_accepted_events=lambda *args, **kwargs: None,
        on_accepted=lambda *args, **kwargs: None,
    )
    generation_res = {
        "verified_facts": _facts(),
        "fact_verification": {
            "mode": "llm", "semantic_status": "checked",
            "rejected": [], "extraction_nonempty": True,
        },
    }
    accepted_side_effects(
        service, 1, _content, generation_res,
        {"accepted": True, "event_id": "event-1"},
    )
    receipt = generation_res["fact_projection"]
    assert receipt["status"] == "current"
    assert receipt["semantic_status"] == "checked"
    assert receipt["memory"]["status"] == "current"
    timeline = json.loads((tmp_path / "system/timeline.json").read_text(encoding="utf-8"))
    assert len(timeline["events"]) == 1
    assert timeline["events"][0]["source_hash"] == _accepted_hash
