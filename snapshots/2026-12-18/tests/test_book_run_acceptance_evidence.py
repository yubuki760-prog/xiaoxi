"""BookRun 不得把无 content_hash/权威状态凭证的 accepted 结果计为正式完成。"""
from __future__ import annotations

import hashlib
import json

from core.book_run import BookRunRunner, BookRunStore


def _digest(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_accepted_state(project, chapter, content, source_status="accepted_ai"):
    body = project / "02_章节" / f"第{chapter:03d}章" / "正文.md"
    body.parent.mkdir(parents=True, exist_ok=True)
    body.write_text(content, encoding="utf-8")
    content_hash = _digest(content)
    state_dir = body.parent / "system"
    state_dir.mkdir(exist_ok=True)
    (state_dir / "state.json").write_text(json.dumps({
        "schema_version": 1, "chapter_num": chapter,
        "accepted_hash": content_hash, "current_content_sha256": content_hash,
        "projection_hash": content_hash, "source_status": source_status,
        "projection_status": "current", "version": 2,
    }), encoding="utf-8")
    return content_hash


class _Adapter:
    def __init__(self, outcome):
        self.outcome = outcome
        self.calls = []

    def generate_chapter(self, run, chapter):
        self.calls.append(chapter)
        return dict(self.outcome)

    def produce_secondary_prose(self, run, chapter, failure):
        return {"outcome": "secondary_prose", "content_hash": "s1", "score": 50}

    def produce_secondary_outline(self, run, chapter, failure):
        return {"outcome": "secondary_outline"}

    def finalize(self, run, report):
        return {"checked": True}


def _run(tmp_path, outcome):
    store = BookRunStore(tmp_path / "project")
    store.create(
        task_id="task-evidence", start_chapter=1, end_chapter=1,
        total_chapters=1, run_id="run-evidence",
    )
    adapter = _Adapter(outcome)
    result = BookRunRunner(store, adapter, owner="evidence", lease_seconds=0).run("run-evidence")
    return result, store.get("run-evidence")


def test_empty_hash_cannot_be_formal_complete(tmp_path):
    result, run = _run(tmp_path, {"outcome": "formal", "success": True, "accepted": True, "score": 80})

    record = run["chapters"]["1"]
    assert record["state"] != "passed"
    assert record["accepted"] is False
    assert result["counts"]["formal"] == 0
    assert result["delivery_status"] != "formal_complete"
    assert result["delivery_status"] in {"secondary_only", "incomplete_work_package"}


def test_hash_mismatch_with_authoritative_state_is_rejected(tmp_path):
    project = tmp_path / "project"
    state_dir = project / "02_章节/第001章/system"
    state_dir.mkdir(parents=True)
    (state_dir / "state.json").write_text(
        '{"schema_version":1,"chapter_num":1,"accepted_hash":"actual-hash",'
        '"source_status":"accepted_ai","version":2}', encoding="utf-8",
    )

    result, run = _run(tmp_path, {
        "outcome": "formal", "success": True, "accepted": True,
        "content_hash": "claimed-hash", "score": 80,
    })

    record = run["chapters"]["1"]
    assert record["state"] != "passed"
    assert record["accepted"] is False
    assert result["counts"]["formal"] == 0
    assert result["delivery_status"] != "formal_complete"
