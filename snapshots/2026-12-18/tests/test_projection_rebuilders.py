"""N4c 真实重建器：章节卡与向量记录必须对应当前 accepted hash。"""
import json
from pathlib import Path

from core.chapter_card_manager import ChapterCardManager
from core.chapter_state_store import ChapterStateStore
from core.projection_rebuilders import rebuild_chapter_card_projection, rebuild_vector_projection

TEXT = "林远走进房间。三张工牌放在桌上，他记住了这个线索。"


def _accepted(root: Path, text=TEXT):
    store = ChapterStateStore(root)
    legacy = store.initialize_legacy(1, text)
    running = store.start_run(1, expected_version=legacy.version, run_id="setup",
                              fencing_token="setup-token", lease_seconds=600)
    candidate = store.write_candidate(1, expected_version=running.version, run_id="setup",
                                      fencing_token="setup-token", content=text)
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="setup", fencing_token="setup-token",
        content_hash=candidate.candidate_hash, quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)
    return accepted.accepted_hash


def test_chapter_card_legacy_signature_and_receipt(tmp_path, monkeypatch):
    accepted_hash = _accepted(tmp_path)
    manager = ChapterCardManager(project_dir=str(tmp_path))
    result = manager.create_chapter_card(
        task_id="task", chapter_num=1, chapter_content=TEXT,
        state_changes={"items": ["工牌"]}, foreshadowing=[{"id": "f1"}],
        new_entities=["林远"], project_dir=str(tmp_path),
    )
    assert result["success"] is True, result
    card_path = tmp_path / "system" / "chapter_cards" / "chapter_0001" / "card.json"
    assert card_path.is_file()
    card = json.loads(card_path.read_text(encoding="utf-8"))
    assert card["chapter_num"] == 1
    assert card["state_changes"] == {"items": ["工牌"]}

    receipt = rebuild_chapter_card_projection(tmp_path, 1, manager=manager)
    assert receipt["status"] == "pending", receipt
    assert "state_changes" in receipt["preserved_fields"]
    state = ChapterStateStore(tmp_path).load(1)
    targets = {item["target"]: item for item in state.derived_invalidations}
    assert targets["chapter_card"]["status"] != "current"

    cards = manager.load_recent_cards("legacy-task-id", count=10)
    assert len(cards) == 1 and cards[0]["chapter_num"] == 1
    assert cards[0]["state_changes"] == {"items": ["工牌"]}


def test_semantics_free_card_rebuilds_current_and_pending_downgrades_false_current(tmp_path):
    accepted_hash = _accepted(tmp_path)
    manager = ChapterCardManager(project_dir=str(tmp_path))
    manager.create_chapter_card(chapter_num=1, content=TEXT)
    receipt = rebuild_chapter_card_projection(tmp_path, 1, manager=manager)
    assert receipt["status"] == "current", receipt
    store = ChapterStateStore(tmp_path)
    targets = {item["target"]: item for item in store.load(1).derived_invalidations}
    assert targets["chapter_card"]["source_hash"] == accepted_hash

    card_path = tmp_path / "system" / "chapter_cards" / "chapter_0001" / "card.json"
    card = json.loads(card_path.read_text(encoding="utf-8"))
    card["foreshadowing"] = [{"id": "old-f", "description": "旧伏笔"}]
    card["quality_score"] = 88
    card_path.write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")
    pending = rebuild_chapter_card_projection(tmp_path, 1, manager=manager)
    assert pending["status"] == "pending"
    assert "quality_score" in pending["preserved_fields"]
    preserved = json.loads(card_path.read_text(encoding="utf-8"))
    assert preserved["quality_score"] == 88
    latest = store.load(1)
    target = next(item for item in latest.derived_invalidations if item["target"] == "chapter_card")
    assert target["status"] == "pending"
    assert target["source_hash"] != accepted_hash or target.get("status") == "pending"


def test_pending_recovery_only_calls_rebuilders_for_noncurrent_targets(tmp_path, monkeypatch):
    import core.projection_rebuilders as module

    accepted_hash = _accepted(tmp_path)
    store = ChapterStateStore(tmp_path)
    store.mark_derived_projections_current(
        1, content_hash=accepted_hash, targets=["chapter_card"],
    )
    calls = []

    def fake_vector(project_dir, chapter):
        calls.append((str(project_dir), chapter))
        latest = store.mark_derived_projections_current(
            chapter, content_hash=accepted_hash, targets=["vector_index"],
        )
        return {"chapter": chapter, "target": "vector_index",
                "status": "current", "state_version": latest.version}

    monkeypatch.setattr(module, "rebuild_vector_projection", fake_vector)
    monkeypatch.setattr(
        module, "rebuild_chapter_card_projection",
        lambda *_args, **_kwargs: calls.append(("unexpected", 1)),
    )

    receipts = module.recover_pending_projections(tmp_path, 1)
    assert calls == [(str(tmp_path), 1)]
    assert [item["target"] for item in receipts] == ["vector_index"]
    assert receipts[0]["status"] == "current"
    targets = {item["target"]: item for item in store.load(1).derived_invalidations}
    assert targets["chapter_card"]["status"] == "current"
    assert targets["vector_index"]["status"] == "current"


def test_semantic_recovery_shares_one_default_extraction(tmp_path, monkeypatch):
    import core.memory_projection_rebuild as memory_module
    import core.projection_rebuilders as module

    _accepted(tmp_path)
    calls = []

    def default_extractor(content, chapter):
        calls.append(chapter)
        return {"entities": [{"name": "林远"}], "hooks": []}

    monkeypatch.setattr(memory_module, "_default_extractor", default_extractor)

    def fake_facts(_dir, chapter, extractor):
        extractor("正文", chapter)
        return {"target": "facts", "status": "current"}

    def fake_foreshadow(_dir, chapter, extractor):
        extractor("正文", chapter)
        return {"target": "foreshadow", "status": "current"}

    monkeypatch.setattr(module, "recover_pending_facts", fake_facts)
    monkeypatch.setattr(module, "recover_pending_foreshadow", fake_foreshadow)

    receipts = module.recover_pending_projections(
        tmp_path, 1, allow_semantic_llm=True,
    )

    assert calls == [1]
    assert [(r["target"], r["status"]) for r in receipts if r["target"] in {"facts", "foreshadow"}] == [
        ("facts", "current"), ("foreshadow", "current"),
    ]


def test_vector_rebuild_verifies_content_hash_without_global_cross_project_leak(tmp_path, monkeypatch):
    accepted_hash = _accepted(tmp_path)
    records = {}
    record_path = tmp_path / "fake_vector.json"

    class FakeVector:
        def store_content(self, content_id, content, metadata):
            import hashlib
            digest = hashlib.md5(content.encode(), usedforsecurity=False).hexdigest()
            records[content_id] = {"content_hash": digest, "metadata": metadata, "content": content}
            record_path.write_text(json.dumps(records[content_id]), encoding="utf-8")
            return {"success": True, "filepath": str(record_path)}

    receipt = rebuild_vector_projection(tmp_path, 1, vector_memory=FakeVector())
    assert receipt["status"] == "current", receipt
    record = records["chapter_0001"]
    assert record["metadata"]["accepted_hash"] == accepted_hash
    state = ChapterStateStore(tmp_path).load(1)
    targets = {item["target"]: item for item in state.derived_invalidations}
    assert targets["vector_index"]["status"] == "current"

    from core.vector_memory import VectorMemory

    real = VectorMemory(project_dir=str(tmp_path))
    real_receipt = rebuild_vector_projection(tmp_path, 1, vector_memory=real)
    assert real_receipt["status"] == "current", real_receipt
    stored = real.get_content_by_chapter(1)
    assert stored["metadata"]["accepted_hash"] == accepted_hash

    changed = TEXT + "他突然改变了决定。"
    store = ChapterStateStore(tmp_path)
    state = store.load(1)
    running = store.start_run(1, expected_version=state.version, run_id="rev",
                              fencing_token="rev-token", lease_seconds=600)
    candidate = store.write_candidate(1, expected_version=running.version, run_id="rev",
                                      fencing_token="rev-token", content=changed)
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="rev", fencing_token="rev-token",
        content_hash=candidate.candidate_hash, quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)
    stale = store.load(1)
    vector_target = next(item for item in stale.derived_invalidations if item["target"] == "vector_index")
    assert vector_target["status"] == "pending"
    assert vector_target["previous_source_hash"] == accepted_hash

