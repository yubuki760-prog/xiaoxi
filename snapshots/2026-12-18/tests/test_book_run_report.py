"""BookRun 最终报告的失败统计与最终 payload 快照。"""

from __future__ import annotations

from pathlib import Path

from tests.book_run_package_fixtures import package_adapter as _package_adapter


def test_report_distinguishes_failed_attempts_candidate_chapters_and_failed_chapters():
    from core.book_run import render_report_markdown

    report = {
        "run_id": "failure-counts", "task_id": "t", "status": "completed",
        "delivery_status": "complete_with_secondary", "stop_reason": "target_finished",
        "target": {"start": 1, "end": 2}, "plan_revision": 3, "current_chapter": 2,
        "counts": {"failed": 0, "secondary_prose": 1, "formal": 1},
        "chapters": {
            "1": {"state": "passed", "failure_history": [{"accepted": False}]},
            "2": {"state": "secondary_prose", "failure_history": [{"accepted": False}, {"accepted": False}]},
        },
        "failure_history": [{"error": "run-level"}],
        "finalization": {"status": "done", "attempts": 1, "errors": []},
    }

    text = render_report_markdown(report)

    assert "重试失败尝试（含候选） | 3" in text
    assert "有失败候选的章 | 2" in text
    assert "最终失败章 | 0" in text
    assert "Run 级错误/失败事件 | 1" in text
    assert "| 失败候选（未 accepted） | 0 |" not in text

def test_report_renders_supplied_finalization_snapshot_without_overwriting():
    from core.book_run import render_report_markdown

    report = {
        "run_id": "final-report", "status": "completed", "target": {"start": 1, "end": 1},
        "counts": {}, "chapters": {}, "finalization": {"status": "done", "attempts": 2, "errors": []},
    }
    text = render_report_markdown(report)
    assert "收尾状态：`done`" in text
    assert "收尾尝试：2" in text

def test_copy_final_report_uses_final_payload_for_markdown(tmp_path):
    adapter = _package_adapter(tmp_path)
    report = {
        "run_id": "final-copy", "status": "completed", "target": {"start": 1, "end": 1},
        "counts": {}, "chapters": {}, "finalization": {"status": "running", "attempts": 1},
    }
    final_report = {
        **report,
        "finalization": {"status": "done", "attempts": 1, "errors": []},
        "export": {"complete": False, "labeled_complete": True, "root": "out"},
        "word_reconciliation": {"actual_words": 123},
    }
    path = adapter._copy_final_report(
        {"run_id": "final-copy", "finalization": {"status": "done", "attempts": 1}},
        report, {"status": "partial"}, {"actual_words": 123},
        final_report["export"], [],
    )

    markdown = Path(path["markdown_path"]).read_text(encoding="utf-8")
    assert "收尾状态：`done`" in markdown
    assert "收尾状态：`running`" not in markdown
    assert "可读标注本完整" in markdown
