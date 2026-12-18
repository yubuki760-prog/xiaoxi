"""GI-20261216-172047-05c9d7：自动伏笔种子缺 accepted hash 不得进入当前上下文/当前种子。

约束（交接单）：只收紧自动种子（chNNN-f* 或 metadata.source ∈
{accepted_fact_projection, auto_plant_from_content}）；无 hash 人工种子不一刀切屏蔽。
"""
from __future__ import annotations

import json

from core.book_final_audit import _read_tracker_audit
from core.quality_foreshadow_view import chapter_allowed, is_auto_seed_row

_PROJECTION = {1: "current"}


def _auto_row(**over):
    row = {
        "seed_id": "ch001-f0001", "chapter_planted": 1,
        "source_hash": "", "status": "planted", "description": "x",
    }
    row.update(over)
    return row


def _manual_row(**over):
    row = {
        "seed_id": "manual-1", "chapter_planted": 1,
        "source_hash": "", "status": "planted", "description": "x",
    }
    row.update(over)
    return row


def test_auto_seed_missing_hash_not_allowed_in_context():
    # RED：当前实现 source_hash 为空跳过校验 → chapter_allowed=True（缺陷）
    accepted = {1: "new-hash"}
    assert chapter_allowed(_auto_row(), accepted, _PROJECTION) is False


def test_auto_seed_mismatched_hash_rejected():
    accepted = {1: "new-hash"}
    assert chapter_allowed(_auto_row(source_hash="old"), accepted, _PROJECTION) is False


def test_auto_seed_bound_hash_allowed():
    accepted = {1: "new-hash"}
    assert chapter_allowed(_auto_row(source_hash="new-hash"), accepted, _PROJECTION) is True


def test_manual_seed_without_hash_still_allowed():
    # 不一刀切：无 hash 人工种子维持历史行为
    accepted = {1: "new-hash"}
    assert chapter_allowed(_manual_row(), accepted, _PROJECTION) is True


def test_auto_metadata_source_detected():
    accepted = {1: "new-hash"}
    row = _manual_row(seed_id="other-1", metadata={"source": "auto_plant_from_content"})
    assert is_auto_seed_row(row) is True
    assert chapter_allowed(row, accepted, _PROJECTION) is False


def test_final_audit_excludes_unverified_auto_seeds_from_current(tmp_path):
    # RED：当前 read_accepted_tracker 把 unbound_current 自动种子计入 seeds
    tracker_path = tmp_path / "foreshadow_tracker.json"
    tracker_path.write_text(json.dumps({
        "foreshadows": [
            _auto_row(),                       # 自动缺 hash → 不得计入 current
            _manual_row(seed_id="manual-2"),   # 人工无 hash → 维持计入
            _auto_row(seed_id="ch001-f0002", source_hash="new-hash"),  # 已绑定 → 计入
        ],
    }, ensure_ascii=False), encoding="utf-8")
    chapters = [{"number": 1, "content_hash": "new-hash"}]

    tracker, error = _read_tracker_audit(tracker_path, chapters)

    assert error == ""
    seed_ids = [row.get("seed_id") for row in tracker["seeds"]]
    assert "ch001-f0001" not in seed_ids
    assert "manual-2" in seed_ids
    assert "ch001-f0002" in seed_ids
    assert tracker["unbound_count"] >= 1
