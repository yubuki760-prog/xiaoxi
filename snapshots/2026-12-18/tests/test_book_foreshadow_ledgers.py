"""终审双伏笔账本：accepted tracker 与旧管理器状态分别核验。"""
from __future__ import annotations

import json


def _coherence():
    class _Coherence:
        def run(self, name):
            return {"checked": True, "findings": [], "llm_calls": 0}
    return _Coherence()


def _seed(seed_id: str, source_hash: str) -> dict:
    return {
        "seed_id": seed_id, "chapter_planted": 1, "description": "关键伏笔",
        "status": "planted", "source_hash": source_hash,
    }


def test_accepted_tracker_is_checked_when_legacy_state_absent(tmp_path):
    from core.book_final_audit import _run_foreshadow_audit

    system = tmp_path / "system"
    system.mkdir()
    (system / "foreshadow_tracker.json").write_text(
        json.dumps({"foreshadows": [_seed("ch001-f0001", "hash-a")]}, ensure_ascii=False),
        encoding="utf-8",
    )
    chapters = [{"number": 1, "content": "正文", "content_hash": "hash-a"}]
    result = _run_foreshadow_audit(_coherence(), chapters, tmp_path, None)
    assert result["tracker_checked"] is True
    assert result["tracker_total_seeds"] == 1
    assert result["ledger_checked"] is True
    assert result["coverage_complete"] is True
    assert result["legacy_ledger"] == {"exists": False, "checked": False, "required": False}
    assert result["findings"] == []


def test_stale_tracker_hash_is_visible_and_legacy_overdue_stays_separate(tmp_path):
    from core.book_final_audit import _run_foreshadow_audit

    system = tmp_path / "system"
    system.mkdir()
    (system / "foreshadow_tracker.json").write_text(
        json.dumps({"foreshadows": [_seed("ch001-old", "old-hash")]}, ensure_ascii=False),
        encoding="utf-8",
    )
    legacy = {"seeds": [{"seed_id": "legacy-1", "chapter_planted": 1}]}
    (system / "foreshadowing_state.json").write_text(
        json.dumps(legacy, ensure_ascii=False), encoding="utf-8",
    )

    class _Seed:
        seed_id = "legacy-1"
        chapter_planted = 1
        description = "旧状态种子"

    class _Manager:
        def __init__(self, path):
            pass

        def detect_overdue_seeds(self, current):
            return [_Seed()]

    chapters = [{"number": 1, "content": "正文", "content_hash": "new-hash"}]
    result = _run_foreshadow_audit(_coherence(), chapters, tmp_path, _Manager)
    assert result["tracker_stale_count"] == 1
    assert any(item.get("seed_id") == "ch001-old" and "hash" in item["issue"]
               for item in result["findings"])
    assert result["legacy_ledger"]["checked"] is True
    assert result["overdue_count"] == 1
    assert result["tracker_current_seeds"] == 0
