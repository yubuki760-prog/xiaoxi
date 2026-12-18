"""无 BookRun 时，失败候选仍须在写作结果中可见且状态诚实。"""

from core.writing_results_presenter import chapter_row


def test_project_failed_candidate_is_visible_without_book_run(tmp_path):
    import json

    from core.ai_controller_writing_entry_mixin import AIWritingEntryMixin
    from core.rejected_candidate_store import list_chapter_result_records

    chapter_dir = tmp_path / "02_章节" / "第001章"
    candidates = chapter_dir / "candidates"
    system_candidates = chapter_dir / "system" / "candidates"
    candidates.mkdir(parents=True)
    system_candidates.mkdir(parents=True)
    digest = "a" * 64
    (chapter_dir / "system" / "state.json").write_text(json.dumps({
        "chapter_num": 1, "source_status": "candidate", "quality_status": "generating",
        "accepted_hash": "", "candidate_hash": digest, "score": None,
    }), encoding="utf-8")
    (candidates / f"failed_20261215_194001_{digest[:16]}.json").write_text(json.dumps({
        "content_sha256": digest, "accepted": False, "score": 87.0,
        "quality_status": "needs_review", "coverage": 0.56,
        "rewrite_stopped_reason": "coverage_regressed",
    }), encoding="utf-8")
    candidate_md = candidates / f"failed_20261215_194001_{digest[:16]}.md"
    candidate_md.write_text("失败候选正文，仅供审阅", encoding="utf-8")
    report = chapter_dir / "质检报告.json"
    report.write_text(json.dumps({"scores": {"score": 87}}), encoding="utf-8")

    records = list_chapter_result_records(tmp_path)
    row = chapter_row(1, records["1"])
    assert row["category"] == "failed"
    assert row["accepted"] is False
    assert row["score"] == 87.0
    assert row["coverage"] == 0.56
    assert row["path"] == str(candidate_md)
    assert row["chapter_report_paths"]["json"] == str(report)

    class Host:
        def get_active_book_run(self, run_id=""):
            return None

        def _current_book_project_dir(self):
            return str(tmp_path)

    result = AIWritingEntryMixin.get_writing_results(Host())
    assert result["run"] is None
    assert result["rows"][0]["state"] == "failed"
    assert result["chapters"]["1"]["candidate_hash"] == digest
    assert result["counts"]["failed"] == 1
