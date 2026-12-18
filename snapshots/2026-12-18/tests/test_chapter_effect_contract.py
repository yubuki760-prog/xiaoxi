"""accepted effect 兼容比较：展示元数据可补，业务效果冲突不得放行。"""

from core.chapter_effect_contract import same_business_effect


def test_effect_compatibility_allows_only_display_metadata():
    previous = {
        "content_hash": "old-hash", "run_id": "run-1",
        "effect": {"task_id": "t", "chapter": 1},
    }
    changed = {
        "content_hash": "new-hash", "run_id": "run-1",
        "effect": {"task_id": "t", "chapter": 1},
    }
    metadata_only = {
        "content_hash": "old-hash", "run_id": "run-1",
        "effect": {
            "task_id": "t", "chapter": 1,
            "event_payload": {"timestamp": "2026-12-08T15:00:00"},
        },
    }

    assert same_business_effect(previous, changed) is False
    assert same_business_effect(previous, metadata_only) is True
