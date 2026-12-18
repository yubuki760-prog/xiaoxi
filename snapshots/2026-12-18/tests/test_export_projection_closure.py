"""GI-20261217-015432-0bb741：导出必须补偿可重建派生投影并诚实汇报闭合状态。

红线：facts/foreshadow 无真实抽取器时保持 pending，禁止空事实冒充 current；
导出 complete 只代表正文覆盖，不得冒充派生投影全部闭合。
"""
from __future__ import annotations

import json
from pathlib import Path

TEXT = "林远走进房间。三张工牌放在桌上。"


def _accepted(root: Path, text: str = TEXT):
    from core.chapter_state_store import ChapterStateStore

    store = ChapterStateStore(root)
    legacy = store.initialize_legacy(1, text)
    running = store.start_run(
        1, expected_version=legacy.version, run_id="r1",
        fencing_token="f1", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="r1",
        fencing_token="f1", content=text,
    )
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="r1",
        fencing_token="f1", content_hash=candidate.candidate_hash,
        quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)
    return store, accepted


def test_export_complete_never_hides_pending_semantic_projections(tmp_path: Path) -> None:
    from core.book_export_service import export_project

    _accepted(tmp_path)
    result = export_project(tmp_path, tmp_path / "export", formats=("md",))

    assert result.complete is True, "正文覆盖完整仍可能派生投影未闭合"
    closure = result.projection_closure
    assert closure["status"] == "partial"
    record = closure["chapters"][0]
    assert record["targets"]["facts"] == "pending"
    assert record["targets"]["foreshadow"] == "pending"
    assert {"facts", "foreshadow"} <= set(closure["pending_targets"])
    assert result.as_dict()["projection_closure"]["status"] == "partial"
    on_disk = json.loads(
        (tmp_path / "export" / "export_manifest.json").read_text(encoding="utf-8"),
    )
    assert on_disk["projection_closure"]["status"] == "partial"


def test_export_recovers_chapter_card_from_real_artifact_without_llm(tmp_path: Path) -> None:
    from core.book_export_service import export_project
    from core.chapter_card_manager import ChapterCardManager

    _accepted(tmp_path)
    manager = ChapterCardManager(project_dir=str(tmp_path))
    manager.create_chapter_card(chapter_num=1, content=TEXT)

    result = export_project(tmp_path, tmp_path / "export2", formats=("md",))
    record = result.projection_closure["chapters"][0]
    assert record["targets"]["chapter_card"] == "current"
    assert record["targets"]["facts"] == "pending"
    assert any(
        item.get("target") == "chapter_card" and item.get("status") == "current"
        for item in record["recovered"]
    ), record["recovered"]
