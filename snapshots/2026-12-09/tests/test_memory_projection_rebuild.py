"""WP-STATE：accepted hash 绑定的幂等记忆投影重建，不伪造语义抽取成功。"""
from __future__ import annotations

import json

import pytest

from core.chapter_state_store import ChapterStateStore
from core.memory_projection_rebuild import rebuild_chapter_memory
from core.quality_context_assembler import assemble_quality_context

TEXT = "修表匠把铜齿轮放回盒中。门外的记者记下编号，答应查明旧案。"


def _accepted(tmp_path, chapter=1):
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(chapter, TEXT)
    running = store.start_run(
        chapter, expected_version=legacy.version, run_id=f"setup-{chapter}",
        fencing_token=f"token-{chapter}", lease_seconds=600,
    )
    candidate = store.write_candidate(
        chapter, expected_version=running.version, run_id=f"setup-{chapter}",
        fencing_token=f"token-{chapter}", content=TEXT,
    )
    accepted = store.commit_candidate(
        chapter, expected_version=candidate.version, run_id=f"setup-{chapter}",
        fencing_token=f"token-{chapter}", content_hash=candidate.candidate_hash,
        quality_status="passed", accepted_by="user",
    )
    store.install_projections(chapter, content_hash=accepted.accepted_hash)
    return accepted.accepted_hash


def _extractor(content, chapter):
    return {
        "summary": "修表匠收好齿轮；记者记录编号并承诺调查。",
        "characters": [{"name": "修表匠"}, {"name": "记者"}, {"name": "不存在的人"}],
        "timeline_events": [{"event": "记者记下编号", "evidence": "记者记下编号"}],
        "foreshadows": [{"description": "旧案尚未查明", "evidence": "答应查明旧案"}],
    }


def test_rebuild_is_hash_bound_and_idempotent(tmp_path):
    accepted_hash = _accepted(tmp_path)
    cards = tmp_path / "03_设定" / "角色卡"
    cards.mkdir(parents=True)
    for name in ("修表匠", "记者"):
        (cards / f"{name}.json").write_text(json.dumps({
            "name": f"[人物与关系] {name}", "aliases": [name],
        }, ensure_ascii=False), encoding="utf-8")

    first = rebuild_chapter_memory(tmp_path, 1, extractor=_extractor)
    second = rebuild_chapter_memory(tmp_path, 1, extractor=_extractor)

    assert first["status"] == "current", first
    assert second["status"] == "current", second
    assert first["content_hash"] == accepted_hash
    assert second["idempotent_replay"] is True
    states = json.loads((tmp_path / "system" / "character_states.json").read_text(encoding="utf-8"))
    assert set(states["characters"]) == {"修表匠", "记者"}
    assert states["characters"]["修表匠"]["chapter_last_seen"] == 1
    timeline = json.loads((tmp_path / "system" / "timeline.json").read_text(encoding="utf-8"))
    assert len(timeline["events"]) == 1
    assert timeline["events"][0]["event_id"] == "ch001-e0001"
    foreshadows = json.loads((tmp_path / "system" / "foreshadow_tracker.json").read_text(encoding="utf-8"))
    assert len(foreshadows["foreshadows"]) == 1
    assert foreshadows["foreshadows"][0]["seed_id"] == "ch001-f0001"
    assert "不存在的人" not in states["characters"]
    store = ChapterStateStore(tmp_path)
    state = store.load(1)
    targets = {item["target"]: item for item in state.derived_invalidations}
    assert targets["summary"]["status"] == "current"
    assert targets["facts"]["status"] == "current"
    assert targets["foreshadow"]["status"] == "current"


def test_empty_extraction_does_not_mark_semantic_projections_current(tmp_path):
    accepted_hash = _accepted(tmp_path)
    result = rebuild_chapter_memory(tmp_path, 1, extractor=lambda content, chapter: {})
    assert result["status"] == "partial"
    assert result["receipts"]["summary"]["status"] == "pending"
    state = ChapterStateStore(tmp_path).load(1)
    targets = {item["target"]: item for item in state.derived_invalidations}
    assert targets["summary"]["status"] != "current"
    assert targets["facts"]["status"] != "current"
    assert targets["foreshadow"]["status"] != "current"
    assert state.accepted_hash == accepted_hash


def test_rebuild_replaces_only_same_chapter_projection_namespace(tmp_path):
    _accepted(tmp_path)
    rebuild_chapter_memory(tmp_path, 1, extractor=_extractor)
    tracker_path = tmp_path / "system" / "foreshadow_tracker.json"
    tracker = json.loads(tracker_path.read_text(encoding="utf-8"))
    tracker["foreshadows"].append({
        "seed_id": "manual-seed-keep", "description": "人工种子保留", "status": "planted",
    })
    tracker["foreshadows"].append({
        "seed_id": "ch002-f0001", "description": "其他章保留", "status": "planted",
    })
    tracker_path.write_text(json.dumps(tracker, ensure_ascii=False), encoding="utf-8")

    def revised_extractor(content, chapter):
        data = _extractor(content, chapter)
        data["foreshadows"] = [{"description": "修订后的新伏笔", "evidence": "答应查明旧案"}]
        return data

    result = rebuild_chapter_memory(tmp_path, 1, extractor=revised_extractor)

    assert result["receipts"]["foreshadow"]["status"] == "current", result
    rows = json.loads(tracker_path.read_text(encoding="utf-8"))["foreshadows"]
    assert [row["seed_id"] for row in rows].count("ch001-f0001") == 1
    chapter_one = [row for row in rows if row["seed_id"].startswith("ch001-")]
    assert len(chapter_one) == 1
    assert chapter_one[0]["description"] == "修订后的新伏笔"
    assert {row["seed_id"] for row in rows} >= {"manual-seed-keep", "ch002-f0001"}


def test_empty_foreshadow_extraction_stales_previous_chapter_projection(tmp_path):
    _accepted(tmp_path)
    rebuild_chapter_memory(tmp_path, 1, extractor=_extractor)

    def no_foreshadows(content, chapter):
        data = _extractor(content, chapter)
        data["foreshadows"] = []
        return data

    result = rebuild_chapter_memory(tmp_path, 1, extractor=no_foreshadows)

    assert result["status"] == "partial", result
    assert result["receipts"]["foreshadow"]["status"] == "stale"
    rows = json.loads(
        (tmp_path / "system" / "foreshadow_tracker.json").read_text(encoding="utf-8")
    )["foreshadows"]
    assert len(rows) == 1
    assert rows[0]["seed_id"] == "ch001-f0001"
    assert rows[0]["evidence_status"] == "stale"
    context = assemble_quality_context({}, {"project_dir": str(tmp_path)}, chapter_num=1)
    assert context is not None
    assert context["foreshadowing"] == []


def test_previous_accepted_hash_foreshadow_is_filtered_but_manual_seed_kept(tmp_path):
    _accepted(tmp_path)
    rebuild_chapter_memory(tmp_path, 1, extractor=_extractor)
    tracker_path = tmp_path / "system" / "foreshadow_tracker.json"
    tracker = json.loads(tracker_path.read_text(encoding="utf-8"))
    tracker["foreshadows"][0]["source_hash"] = "previous-accepted-hash"
    tracker["foreshadows"].append({"seed_id": "manual", "description": "全局人工伏笔"})
    tracker_path.write_text(json.dumps(tracker, ensure_ascii=False), encoding="utf-8")

    context = assemble_quality_context({}, {"project_dir": str(tmp_path)}, chapter_num=2)

    assert context is not None
    assert [row["seed_id"] for row in context["foreshadowing"]] == ["manual"]


def test_no_accepted_hash_refuses_without_writing_memory(tmp_path):
    ChapterStateStore(tmp_path).initialize_legacy(1, TEXT)
    with pytest.raises(ValueError, match="accepted"):
        rebuild_chapter_memory(tmp_path, 1, extractor=_extractor)
    assert not (tmp_path / "system" / "character_states.json").exists()
