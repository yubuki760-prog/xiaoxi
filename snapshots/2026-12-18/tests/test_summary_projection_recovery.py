"""summary 派生投影：只从当前 hash 的可信既有摘要恢复回执。"""
import json

from core.chapter_state_store import ChapterStateStore
from core.projection_rebuilders import recover_pending_projections
from core.summary_projection_recovery import recover_summary_receipt as rebuild_summary_receipt_from_artifact
from tests.test_projection_rebuilders import TEXT, _accepted


def _write_summary(root, summary, accepted_hash, status="actual_chapter_summary"):
    directory = root / "02_章节" / "第001章"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "chapter_001.json").write_text(json.dumps({
        "summary": summary, "summary_status": status,
        "summary_provenance": status, "content_hash": accepted_hash,
    }, ensure_ascii=False), encoding="utf-8")


def _mark_other_targets_current(store, accepted_hash):
    store.mark_derived_projections_current(
        1, content_hash=accepted_hash, targets=["chapter_card", "vector_index"],
    )


def test_safe_summary_recovers_and_is_idempotent(tmp_path):
    accepted_hash = _accepted(tmp_path)
    _write_summary(tmp_path, "林远发现工牌并记住线索。", accepted_hash)
    result = rebuild_summary_receipt_from_artifact(tmp_path, 1)
    assert result is not None
    assert result["status"] == "current"
    replay = rebuild_summary_receipt_from_artifact(tmp_path, 1)
    assert replay is not None
    assert replay["status"] == "current"
    target = next(x for x in ChapterStateStore(tmp_path).load(1).derived_invalidations
                  if x["target"] == "summary")
    assert target["status"] == "current"
    assert target["source_hash"] == accepted_hash


def test_excerpt_or_missing_summary_stays_pending(tmp_path):
    accepted_hash = _accepted(tmp_path)
    _write_summary(tmp_path, TEXT, accepted_hash, "content_excerpt_pending_rebuild")
    assert rebuild_summary_receipt_from_artifact(tmp_path, 1) is None
    _write_summary(tmp_path, "", accepted_hash)
    assert rebuild_summary_receipt_from_artifact(tmp_path, 1) is None
    target = next(x for x in ChapterStateStore(tmp_path).load(1).derived_invalidations
                  if x["target"] == "summary")
    assert target["status"] == "pending"


def test_current_false_receipt_with_excerpt_is_downgraded(tmp_path):
    from core.summary_projection_recovery import audit_summary_receipt

    accepted_hash = _accepted(tmp_path)
    _write_summary(tmp_path, TEXT, accepted_hash, "content_excerpt_pending_rebuild")
    store = ChapterStateStore(tmp_path)
    store.mark_derived_projections_current(1, content_hash=accepted_hash, targets=["summary"])
    receipt = audit_summary_receipt(tmp_path, 1)
    assert receipt["status"] == "pending"
    target = next(
        item for item in ChapterStateStore(tmp_path).load(1).derived_invalidations
        if item["target"] == "summary"
    )
    assert target["status"] == "pending"
    assert target["reason"] == "summary_content_excerpt_or_missing"


def test_pending_recovery_schedules_only_noncurrent_summary(tmp_path, monkeypatch):
    import core.projection_rebuilders as module

    accepted_hash = _accepted(tmp_path)
    _write_summary(tmp_path, "林远发现工牌并记住线索。", accepted_hash)
    store = ChapterStateStore(tmp_path)
    _mark_other_targets_current(store, accepted_hash)
    monkeypatch.setattr(module, "rebuild_chapter_card_projection", lambda *_: {})
    monkeypatch.setattr(module, "rebuild_vector_projection", lambda *_: {})
    receipts = recover_pending_projections(tmp_path, 1)
    assert [x["target"] for x in receipts] == ["summary"]
    assert receipts[0]["status"] == "current"

    store.mark_derived_projections_current(1, content_hash=accepted_hash, targets=["summary"])
    monkeypatch.setattr(
        "core.summary_projection_recovery.recover_summary_receipt",
        lambda *_: (_ for _ in ()).throw(AssertionError("must skip current summary")),
    )
    assert recover_pending_projections(tmp_path, 1) == []
