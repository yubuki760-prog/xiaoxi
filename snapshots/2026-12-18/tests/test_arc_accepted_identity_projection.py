"""弧路径 accepted 事件身份、消费回执与派生投影接线回归。"""
from __future__ import annotations

from types import SimpleNamespace

import core.chapter_accepted_effects as effects
import core.projection_rebuilders as rebuilders
from core.chapter_state_store import ChapterStateStore
from tests.test_chapter_persistence_live_path import _accepted_subscriber


def test_arc_six_piece_carries_accepted_identity_and_marks_consumed(tmp_path, monkeypatch):
    import core.arc_six_piece_persistence as arc_persist
    import core.chapter_accepted_summary as accepted_summary

    content = "他把三张工牌收进包里，决定查明真相。" * 4
    sub = _accepted_subscriber(tmp_path, content)
    monkeypatch.setattr(arc_persist, "_subscriber", lambda *_args: sub)
    commit = {
        "accepted": True, "event_id": "accepted-event-1",
        "content_hash": ChapterStateStore(tmp_path).load(1).accepted_hash,
        "state_version": 1,
    }
    monkeypatch.setattr(accepted_summary, "generate_accepted_summary", lambda *_a, **_k: {
        "summary": "他发现工牌并决定追查。", "status": "actual_chapter_summary",
    })
    gen = {
        "summary": "", "summary_status": "missing_pending_rebuild",
        "_accepted_commit": commit,
    }
    ok = arc_persist.persist_arc_six_piece(
        {"project_dir": str(tmp_path)}, 1, content, content, gen,
        {"passed": True, "score": 88},
    )
    assert ok is True
    state = ChapterStateStore(tmp_path).load(1)
    assert state.consumed_events["accepted-event-1"]
    assert gen["summary_status"] == "actual_chapter_summary"


def test_accepted_side_effects_rebuilds_foreshadow_card_and_vector(tmp_path, monkeypatch):
    from tests.test_accepted_fact_snapshot_projection import _facts

    content = "沈砚秋把芯片放在桌上。林默推门进来。"
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, content)
    running = store.start_run(1, expected_version=legacy.version, run_id="setup",
                              fencing_token="setup-token", lease_seconds=600)
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="setup",
        fencing_token="setup-token", content=content,
    )
    store.commit_candidate(
        1, expected_version=candidate.version, run_id="setup",
        fencing_token="setup-token", content_hash=candidate.candidate_hash,
        quality_status="passed", score=88,
    )
    calls = []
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
    monkeypatch.setattr(
        "core.projection_foreshadow_recovery.recover_foreshadow_from_facts_snapshot",
        lambda project, chapter: calls.append("foreshadow") or {
            "target": "foreshadow", "status": "current",
        },
    )
    monkeypatch.setattr(
        rebuilders, "rebuild_chapter_card_projection",
        lambda project, chapter: calls.append("chapter_card") or {
            "target": "chapter_card", "status": "current",
        },
    )
    monkeypatch.setattr(
        rebuilders, "rebuild_vector_projection",
        lambda project, chapter: calls.append("vector_index") or {
            "target": "vector_index", "status": "current",
        },
    )
    effects.accepted_side_effects(
        service, 1, content, generation_res,
        {"accepted": True, "event_id": "event-1"},
    )
    assert calls == ["foreshadow", "chapter_card", "vector_index"]
    assert generation_res["derived_projections"][-1]["status"] == "current"
