"""N4c 端到端：修订采纳、重启、章节卡/向量重建、导出 manifest 与 hash 一致。"""
from __future__ import annotations

import json
from pathlib import Path


def test_revision_restart_projection_rebuild_and_export_consistency(tmp_path: Path) -> None:
    from core.book_export_service import export_project, load_export_chapters
    from core.chapter_state_store import ChapterStateStore
    from core.projection_rebuilders import (
        rebuild_chapter_card_projection,
        rebuild_vector_projection,
    )
    from core.prose_local_revision import create_revision_candidate
    from core.prose_revision_service import RevisionService

    text = "林远有三张工牌。"
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, text)
    running = store.start_run(
        1, expected_version=legacy.version, run_id="setup",
        fencing_token="setup-token", lease_seconds=600,
    )
    original = store.write_candidate(
        1, expected_version=running.version, run_id="setup",
        fencing_token="setup-token", content=text,
    )
    accepted = store.commit_candidate(
        1, expected_version=original.version, run_id="setup",
        fencing_token="setup-token", content_hash=original.candidate_hash,
        quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)

    running = store.start_run(
        1, expected_version=store.load(1).version, run_id="rev-run",
        fencing_token="rev-token", lease_seconds=600,
    )
    report = create_revision_candidate(
        tmp_path, chapter_num=1, base_text=text, protected_facts=["三张工牌"],
        plan={"replacements": [{
            "start": 0, "end": len(text), "replacement": "林远手里有三张工牌。",
        }]},
        run_id="rev-run", fencing_token="rev-token", expected_version=running.version,
        idempotency_key="restart-e2e",
    )
    impact = report["derived_impact"]
    assert [item["target"] for item in impact["items"]] == [
        "summary", "facts", "chapter_card", "vector_index",
        "foreshadow", "audit", "export",
    ]
    assert all(item["required_action"] for item in impact["items"])
    assert impact["replays_first_accept_effects"] is False
    assert json.loads(report["report_path"] and Path(report["report_path"]).read_text(encoding="utf-8"))[
        "derived_impact"
    ] == impact

    service = RevisionService(
        tmp_path, chapter_num=1,
        quality_evaluator=lambda *_: {"score": 80, "passed": True, "quality_status": "passed"},
    )
    adopted = service.adopt(report)
    assert adopted["accepted_hash"] == report["candidate_hash"]
    after_adopt = service.store.load(1)
    replay = service.adopt(report)
    after_replay = service.store.load(1)
    assert replay["idempotent_replay"] is True
    assert after_replay.effects == after_adopt.effects
    assert after_replay.processed_events == after_adopt.processed_events

    reopened = ChapterStateStore(tmp_path).load(1)
    assert reopened.accepted_hash == report["candidate_hash"]
    stale = {item["target"]: item["status"] for item in reopened.derived_invalidations}
    assert stale["chapter_card"] != "current" and stale["vector_index"] != "current"

    card = rebuild_chapter_card_projection(tmp_path, 1)
    vector = rebuild_vector_projection(tmp_path, 1)
    assert card["status"] == "current", card
    assert vector["status"] == "current", vector

    result = export_project(tmp_path, tmp_path / "export", formats=("md",))
    assert result.success is True, "采纳后已按新 hash 自动复评通过，应允许导出"
    assert store.load(1).score == 80

    reevaluated = store.record_quality_for_hash(
        1, content_hash=report["candidate_hash"], quality_status="passed", score=88,
        disposition="reevaluated_for_revision",
    )
    assert reevaluated.score == 88
    assert reevaluated.quality_status == "passed"
    assert store.load(1).quality_status == "passed"
    result = export_project(tmp_path, tmp_path / "export", formats=("md",))
    assert result.success is True
    state = ChapterStateStore(tmp_path).load(1)
    statuses = {item["target"]: item["status"] for item in state.derived_invalidations}
    assert statuses["chapter_card"] == "current"
    assert statuses["vector_index"] == "current"
    assert statuses["export"] == "current"
    assert state.derived_projection_status == "partial"

    chapters, problems = load_export_chapters(tmp_path)
    assert problems == [] and chapters[0].accepted_hash == report["candidate_hash"]
    assert chapters[0].content == "林远手里有三张工牌。"
    manifest = result.manifest
    assert manifest["previous_manifest_preserved"]
    assert (tmp_path / "export" / "export_manifest.json").is_file()
    record = manifest["chapters"][0]
    assert record["accepted_hash"] == report["candidate_hash"]
    assert record["state_version"] == state.version
    assert record["derived_projection_status"] == "partial"
    assert manifest["projection_receipts"][0]["state_version"] == state.version


def test_failed_revision_reevaluation_still_blocks_export(tmp_path: Path) -> None:
    from core.book_export_service import export_project
    from core.chapter_state_store import ChapterStateStore
    from core.prose_revision_service import RevisionService

    text = "林远有三张工牌。"
    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, text)
    running = store.start_run(1, expected_version=legacy.version, run_id="setup", fencing_token="setup", lease_seconds=600)
    original = store.write_candidate(1, expected_version=running.version, run_id="setup", fencing_token="setup", content=text)
    store.commit_candidate(1, expected_version=original.version, run_id="setup", fencing_token="setup", content_hash=original.candidate_hash, quality_status="passed")

    def broken(*_args):
        raise RuntimeError("evaluator unavailable")

    service = RevisionService(tmp_path, chapter_num=1, quality_evaluator=broken)
    report = service.prepare(
        plan={"replacements": [{"start": 0, "end": len(text), "replacement": "林远手里有三张工牌。"}]},
        protected_facts=["三张工牌"], idempotency_key="failed-export",
    )
    adopted = service.adopt(report)
    assert adopted["quality_reevaluation"]["status"] == "failed"
    result = export_project(tmp_path, tmp_path / "export-failed", formats=("md",))
    assert result.success is False


def test_restart_summary_current_does_not_clear_stale_facts_warning(tmp_path):
    from core.chapter_generator import ChapterGenerator
    from core.chapter_state_store import ChapterStateStore

    store = ChapterStateStore(tmp_path)
    legacy = store.initialize_legacy(1, "旧稿")
    running = store.start_run(
        1, expected_version=legacy.version, run_id="facts-run",
        fencing_token="facts-token", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="facts-run",
        fencing_token="facts-token", content="修订后的正文",
    )
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="facts-run",
        fencing_token="facts-token", content_hash=candidate.candidate_hash,
        quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)
    store.mark_derived_projections_current(
        1, content_hash=accepted.accepted_hash, targets=["summary"],
    )

    reopened = ChapterStateStore(tmp_path)
    context = reopened.summary_context(1, {"chapter": 1, "summary": "重启后的新摘要"})
    generator = ChapterGenerator()
    generator.task_plan = {"project_dir": str(tmp_path)}
    memory = ChapterGenerator._collect_memory_state(
        generator, {"previous_summaries": [context]}, 2,
    )
    assert context["summary_usable_as_current"] is True
    assert context["facts_projection_status"] == "pending"
    assert context["facts_usable_as_current"] is False
    assert any("人物/事实投影" in text for text in memory["facts"])
