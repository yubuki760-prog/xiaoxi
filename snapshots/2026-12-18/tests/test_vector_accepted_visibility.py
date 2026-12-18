"""向量读取不得暴露未接受/旧稿；候选章节卡接受后可幂等替换。"""
from __future__ import annotations

import hashlib
import json

from core.chapter_state_store import ChapterStateStore
from core.vector_memory import VectorMemory

TEXT = "修表匠把铜齿轮放回盒中。门外的记者记下编号，答应查明旧案。"


def _accepted(tmp_path) -> str:
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, TEXT)
    running = store.start_run(
        1, expected_version=legacy.version, run_id="setup-vector",
        fencing_token="token-vector", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="setup-vector",
        fencing_token="token-vector", content=TEXT,
    )
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="setup-vector",
        fencing_token="token-vector", content_hash=candidate.candidate_hash,
        quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)
    return accepted.accepted_hash


def test_vector_reads_hide_unaccepted_and_stale_records(tmp_path):
    _accepted(tmp_path)
    vector = VectorMemory(project_dir=str(tmp_path), log_callback=lambda *_a, **_k: None)
    assert vector.store_content(
        "chapter_0001", TEXT, {"chapter": 1, "source": "accepted"},
    )["success"] is True
    assert vector.store_content(
        "chapter_0003", "未接受的旧稿内容，不能进入后续检索。",
        {"chapter": 3, "source": "chapter_generator.commit"},
    )["success"] is True
    vector._index_character_mentions("chapter_0001", ["沈砚秋"], 1)
    vector._index_character_mentions("chapter_0003", ["沈砚秋"], 3)
    vector._index_key_events("chapter_0001", ["accepted 事件"], 1)
    vector._index_key_events("chapter_0003", ["旧稿事件"], 3)

    assert vector.get_content_by_chapter(3) is None
    assert vector.get_content_by_chapter(1) is not None
    assert vector.search_content("旧稿 检索", limit=10) == []
    assert [row["chapter"] for row in vector.search_character_mentions("沈砚秋")] == [1]
    assert [row["chapter"] for row in vector.search_key_events(chapter_range=(1, 3))] == [1]

    rebuilt = vector.rebuild_indexes()
    assert rebuilt["success"] is True
    assert rebuilt["records_indexed"] == 1
    assert vector.get_content_by_chapter(3) is None


def test_candidate_card_is_replaced_after_acceptance_without_force_flag(tmp_path):
    from core.chapter_card_manager import ChapterCardManager
    from core.projection_rebuilders import rebuild_chapter_card_projection

    accepted_hash = _accepted(tmp_path)
    manager = ChapterCardManager(project_dir=str(tmp_path), log_callback=lambda *_a, **_k: None)
    result = manager.create_chapter_card(
        chapter_num=1, content=TEXT, projection_status="candidate_unaccepted",
    )
    assert result["card"]["projection_status"] == "candidate_unaccepted"
    path = tmp_path / "system/chapter_cards/chapter_0001/card.json"
    card = json.loads(path.read_text(encoding="utf-8"))
    card["foreshadowing"] = [{"id": "candidate-f", "description": "候选草稿伏笔"}]
    path.write_text(json.dumps(card, ensure_ascii=False), encoding="utf-8")

    receipt = rebuild_chapter_card_projection(tmp_path, 1)
    assert receipt["status"] == "current", receipt
    recovered = json.loads(path.read_text(encoding="utf-8"))
    assert recovered.get("foreshadowing") != [{"id": "candidate-f", "description": "候选草稿伏笔"}]
    assert recovered["accepted_hash"] == accepted_hash
    assert hashlib.sha256(TEXT.encode()).hexdigest() == accepted_hash
