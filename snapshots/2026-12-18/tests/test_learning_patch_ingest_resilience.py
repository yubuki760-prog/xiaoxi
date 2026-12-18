"""P312: malformed learning result batches must not abort patch ingestion."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from core.learning_patch_interface import LearningPatchInterface


def _interface(tmp_path: Path) -> LearningPatchInterface:
    return LearningPatchInterface(tmp_path)


def test_ingest_skips_non_mapping_results(tmp_path: Path) -> None:
    interface = _interface(tmp_path)

    report = interface.ingest_upgrade_result(
        {"source": "scan", "results": [None, "bad", {"title": "valid", "goal": "g"}]}
    )

    assert report["created_count"] >= 1
    assert any(
        patch.get("payload", {}).get("label") == "valid"
        for patch in report["patches"]
        if isinstance(patch.get("payload"), dict)
    )


def test_ingest_non_list_results_returns_empty(tmp_path: Path) -> None:
    interface = _interface(tmp_path)

    for results in ({"title": "not-list"}, "bad", 7):
        report = interface.ingest_upgrade_result({"results": results})
        assert report["patches"] == []
        assert report["success"] is False


def test_next_candidates_string_not_split_into_characters(tmp_path: Path) -> None:
    interface = _interface(tmp_path)
    item: dict[str, Any] = {
        "title": "result",
        "evidence": {"payload": {"next_candidates": "增加伏笔回收检查"}},
    }

    created = interface._register_result_candidates(item, "scan")

    assert created == []


def test_next_candidates_list_keeps_non_empty_entries(tmp_path: Path) -> None:
    interface = _interface(tmp_path)
    item = {
        "title": "result",
        "evidence": {"payload": {"next_candidates": ["增加伏笔回收检查", None, ""]}},
    }

    created = interface._register_result_candidates(item, "scan")

    # 每条需求会生成多个具体补丁；这里只验证仅一个非空候选被处理。
    assert created
    assert all(
        "增加伏笔回收检查" in str(patch.get("requirement") or "")
        for patch in created
        if patch.get("patch_type") == "background_event"
    )
