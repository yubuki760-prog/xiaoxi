"""N4c facts 快照：hash 绑定、证据过滤、失败显式状态与后续章消费。"""
import json
from pathlib import Path

import pytest

from core.chapter_state_store import ChapterStateStore
from core.projection_fact_rebuild import load_fact_snapshot, rebuild_chapter_facts_projection

TEXT = "林远走进房间。三张工牌放在桌上，他记住了这个线索。"


def _accepted(root: Path) -> str:
    store = ChapterStateStore(root)
    legacy = store.initialize_legacy(1, TEXT)
    running = store.start_run(
        1, expected_version=legacy.version, run_id="setup",
        fencing_token="setup-token", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="setup",
        fencing_token="setup-token", content=TEXT,
    )
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="setup",
        fencing_token="setup-token", content_hash=candidate.candidate_hash,
        quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)
    return accepted.accepted_hash


def test_snapshot_binds_hash_and_does_not_mark_global_foreshadow_current(tmp_path):
    accepted_hash = _accepted(tmp_path)

    def extractor(content, chapter):
        assert content == TEXT
        assert chapter == 1
        return {
            "character_entries": [{
                "character": "林远", "content": "记住工牌线索",
                "evidence": "他记住了这个线索",
            }],
            "hooks": [{"name": "工牌", "description": "三张工牌", "evidence": "三张工牌放在桌上"}],
        }

    receipt = rebuild_chapter_facts_projection(
        tmp_path, 1, extractor=extractor, verify_mode="t1_only",
    )
    assert receipt["status"] == "current", receipt
    assert receipt["targets"] == ["facts"]
    path = tmp_path / "02_章节" / "第001章" / "system" / "projections" / "facts.json"
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    assert snapshot["accepted_hash"] == accepted_hash
    assert len(snapshot["facts"]["character_entries"]) == 1
    assert len(snapshot["facts"]["hooks"]) == 1
    assert snapshot["verification"] == {"mode": "t1_only", "semantic_status": "not_checked"}
    targets = {item["target"]: item for item in ChapterStateStore(tmp_path).load(1).derived_invalidations}
    assert targets["facts"]["status"] == "current"
    assert targets["foreshadow"]["status"] != "current"


def test_bad_evidence_is_rejected_and_extraction_failure_marks_failed(tmp_path):
    accepted_hash = _accepted(tmp_path)

    def bad_evidence(_content, _chapter):
        return {"hooks": [{"name": "伪证", "description": "正文没有", "evidence": "不存在的原文"}]}

    receipt = rebuild_chapter_facts_projection(
        tmp_path, 1, extractor=bad_evidence, verify_mode="t1_only",
    )
    assert receipt["status"] == "current", receipt
    path = tmp_path / "02_章节" / "第001章" / "system" / "projections" / "facts.json"
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    assert snapshot["facts"]["hooks"] == []
    assert snapshot["rejected"]

    def broken(_content, _chapter):
        message = "extract unavailable"
        raise RuntimeError(message)

    failed = rebuild_chapter_facts_projection(tmp_path, 1, extractor=broken)
    assert failed["status"] == "failed"
    facts = next(
        item for item in ChapterStateStore(tmp_path).load(1).derived_invalidations
        if item["target"] == "facts"
    )
    assert facts["status"] == "failed"
    assert facts["source_hash"] == accepted_hash


def test_rejected_character_entries_do_not_enter_snapshot(tmp_path):
    _accepted(tmp_path)

    def extractor(_content, _chapter):
        return {"character_entries": [
            {"character": "林远", "content": "记住工牌线索", "evidence": "他记住了这个线索"},
            {"character": "伪证者", "content": "携带不存在的钥匙", "evidence": "正文没有这句话"},
        ]}

    receipt = rebuild_chapter_facts_projection(
        tmp_path, 1, extractor=extractor, verify_mode="t1_only",
    )
    assert receipt["status"] == "current", receipt
    path = tmp_path / "02_章节" / "第001章" / "system" / "projections" / "facts.json"
    snapshot = json.loads(path.read_text(encoding="utf-8"))
    entries = snapshot["facts"]["character_entries"]
    assert [item["character"] for item in entries] == ["林远"]
    assert len(snapshot["rejected"]) == 1


def test_malformed_snapshot_shape_is_invalid_not_type_error(tmp_path):
    path = tmp_path / "facts.json"
    invalid_values = [
        [], None,
        {"schema_version": 1, "accepted_hash": "hash", "facts": {}, "chapter": "bad"},
        {"schema_version": 1, "accepted_hash": "hash", "facts": {}, "chapter": 0},
        {"schema_version": 1, "accepted_hash": "hash", "facts": {}, "chapter": 1,
         "verification": []},
        {"schema_version": 1, "accepted_hash": "hash", "chapter": 1,
         "facts": {"character_entries": "not-a-list"}},
    ]
    for value in invalid_values:
        path.write_text(json.dumps(value), encoding="utf-8")
        with pytest.raises(ValueError, match="invalid_fact_snapshot"):
            load_fact_snapshot(path)


def test_pipeline_without_llm_is_explicit_skip_not_semantic_success(tmp_path):
    _accepted(tmp_path)
    receipt = rebuild_chapter_facts_projection(
        tmp_path, 1,
        extractor=lambda _content, _chapter: {"hooks": [{
            "name": "工牌", "description": "三张工牌", "evidence": "三张工牌放在桌上",
        }]},
    )
    assert receipt["status"] == "current"
    assert receipt["verification"] == {"mode": "skip", "semantic_status": "not_checked"}


def test_corrupt_snapshot_degrades_to_warning_instead_of_empty_facts(tmp_path):
    from core.chapter_generator import ChapterGenerator

    path = tmp_path / "facts.json"
    path.write_text("{not-json", encoding="utf-8")
    lines = ChapterGenerator._fact_snapshot_lines(str(path))
    assert len(lines) == 1
    assert "快照读取失败" in lines[0]


def test_snapshot_flows_through_context_bridge_to_later_chapter_memory(tmp_path):
    from core.chapter_generator import ChapterGenerator
    from core.context_state_bridge import enrich_summaries

    accepted_hash = _accepted(tmp_path)
    rebuild_chapter_facts_projection(
        tmp_path, 1,
        extractor=lambda _content, _chapter: {"character_entries": [{
            "character": "林远", "content": "记住工牌线索", "evidence": "他记住了这个线索",
        }]},
        verify_mode="t1_only",
    )
    rows = enrich_summaries(
        [{"chapter": 1, "summary": "摘要"}], "task",
        locate_project_dir=lambda _task: str(tmp_path), log=lambda *_a, **_k: None,
    )
    assert rows[0]["facts_usable_as_current"] is True
    assert rows[0]["facts_snapshot_path"]
    generator = ChapterGenerator()
    generator.task_plan = {"project_dir": str(tmp_path)}
    memory = ChapterGenerator._collect_memory_state(
        generator, {"previous_summaries": rows}, 2,
    )
    joined = "\n".join(memory["facts"])
    assert "林远记住工牌线索" in joined
    assert "尚未完成独立语义复核" in joined
    assert ChapterStateStore(tmp_path).load(1).accepted_hash == accepted_hash
