"""BookRun 自动收尾：30/47 章审计、字数只报告、工作包失败可见。"""

from __future__ import annotations

import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest

from core.book_run import BookRunRunner, BookRunStore
from core.book_run_adapter import ActiveChainBookAdapter


class Inspector:
    def inspect_chapter(self, **kwargs):
        return {"score": 80, "passed": True, "l0_violations": []}


class Generator:
    def generate_chapter(self, **kwargs):
        number = kwargs["chapter_num"]
        path = Path(kwargs["task_plan"]["project_dir"]) / "02_章节" / f"第{number:03d}章" / "正文.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"第{number}章\n\n" + "正文内容。" * 20, encoding="utf-8")
        return {"success": True, "filepath": str(path)}


def _harness(tmp_path: Path, chapters: int, expected_words: int = 0):
    controller = SimpleNamespace(
        chapter_generator=Generator(), quality_inspector=Inspector(),
        progress_tracker=SimpleNamespace(update_progress=lambda **kwargs: None),
        outline_manager=None, coherence_audit_scheduler=None,
        _log=lambda *args, **kwargs: None,
        _gcb_build_outline_context=lambda *args: {"chapters": []},
        _read_chapter_content_from_disk=lambda result, plan, number: Path(result["filepath"]).read_text(encoding="utf-8"),
    )
    plan = {
        "task_id": "task-final", "project_dir": str(tmp_path), "total_chapters": chapters,
        "total_word_count": expected_words, "genre": "", "quality_rules": {},
    }
    store = BookRunStore(tmp_path)
    run = store.create(
        run_id="run-final", task_id="task-final", start_chapter=1,
        end_chapter=chapters, total_chapters=chapters, plan_revision=1,
    )
    adapter = ActiveChainBookAdapter(controller, plan, project_dir=tmp_path)
    return controller, store, run, adapter


@pytest.mark.parametrize("chapters", [30, 47])
def test_full_book_finalize_runs_audit_once_and_never_rewrites_for_word_deviation(tmp_path, chapters):
    controller, store, run, adapter = _harness(tmp_path, chapters, expected_words=1)
    audit_calls = []
    original_audit = adapter._run_final_audit

    def counting_audit(run_data, report, errors):
        audit_calls.append(run_data["run_id"])
        return original_audit(run_data, report, errors)

    adapter._run_final_audit = counting_audit
    before = {}
    result = BookRunRunner(store, adapter, lease_seconds=0).run(run["run_id"])
    assert result["status"] == "completed"
    assert audit_calls == ["run-final"]
    for number in range(1, chapters + 1):
        path = tmp_path / "02_章节" / f"第{number:03d}章" / "正文.md"
        before[number] = hashlib.sha256(path.read_bytes()).hexdigest()
    report = store.get("run-final")["finalization"]["result"]
    assert report["audit"]["status"] == "partial"  # 持久台账/语义覆盖仍显式不完整
    assert set(report["audit"]["checks"]) >= {"timeline", "characters", "foreshadow", "repetition", "chapter_endings"}
    assert all(report["audit"]["checks"][name]["status"] != "skipped" for name in ("timeline", "characters", "foreshadow", "repetition", "chapter_endings"))
    final_report_path = tmp_path / "06_导出" / "BookRun_run-final_最终报告.json"
    import json
    final_report = json.loads(final_report_path.read_text(encoding="utf-8"))
    assert final_report["word_reconciliation"]["action"] == "report_only_no_trim_or_padding"
    assert final_report["word_reconciliation"]["deviation_ratio"] > 0.35
    for number, digest in before.items():
        path = tmp_path / "02_章节" / f"第{number:03d}章" / "正文.md"
        assert hashlib.sha256(path.read_bytes()).hexdigest() == digest
