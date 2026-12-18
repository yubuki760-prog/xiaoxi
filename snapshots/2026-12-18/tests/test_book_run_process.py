"""真实 Python 子进程强杀后的 BookRun 恢复验收（不使用进程内异常模拟）。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

from core.book_run import BookRunStore

DRIVER = r"""
import hashlib, json, os, sys
from pathlib import Path
from core.book_run import BookRunStore, BookRunRunner


def evidence(chapter):
    content = f"第{chapter}章 进程恢复测试正文，用于验证交付凭证。\n" * 3
    digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
    directory = project / "02_章节" / f"第{chapter:03d}章"
    (directory / "system").mkdir(parents=True, exist_ok=True)
    (directory / "正文.md").write_text(content, encoding="utf-8")
    (directory / "system" / "state.json").write_text(json.dumps({
        "schema_version": 1, "chapter_num": chapter, "accepted_hash": digest,
        "current_content_sha256": digest, "projection_hash": digest,
        "source_status": "accepted_ai", "projection_status": "current", "version": 2,
    }), encoding="utf-8")
    return digest

project = Path(sys.argv[1])
run_id = sys.argv[2]
kill_chapter = int(sys.argv[3])
store = BookRunStore(project)

class Adapter:
    def generate_chapter(self, run, chapter):
        marker = project / "calls.jsonl"
        with marker.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"pid": os.getpid(), "chapter": chapter}, ensure_ascii=False) + "\n")
        if chapter == kill_chapter:
            os._exit(17)
        return {"outcome": "formal", "score": 80, "content_hash": evidence(chapter)}

    def finalize(self, run, report):
        (project / "finalized.json").write_text(json.dumps(report["counts"]), encoding="utf-8")
        return {"success": True}

BookRunRunner(store, Adapter(), owner=f"pid-{os.getpid()}", lease_seconds=0).run(run_id)
"""


def run_child(project: Path, run_id: str, kill_chapter: int) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1]) + os.pathsep + env.get("PYTHONPATH", "")
    return subprocess.run(
        [sys.executable, "-c", DRIVER, str(project), run_id, str(kill_chapter)],
        cwd=Path.cwd(), env=env, capture_output=True, text=True, timeout=60,
    )


def test_real_process_kills_after_chapter_one_and_two_auto_resume(tmp_path):
    store = BookRunStore(tmp_path)
    store.create(
        run_id="run-process", task_id="task-process", start_chapter=1,
        end_chapter=3, total_chapters=3, plan_revision=1,
    )

    first = run_child(tmp_path, "run-process", 1)
    assert first.returncode == 17, first.stderr
    assert store.get("run-process")["current_chapter"] == 1

    second = run_child(tmp_path, "run-process", 2)
    assert second.returncode == 17, second.stderr
    # 第 1 章已提交；第 2 章生成调用中被强杀，未留下 accepted 记录。
    assert store.get("run-process")["current_chapter"] == 2
    assert "2" not in store.get("run-process")["chapters"]

    third = run_child(tmp_path, "run-process", 0)
    assert third.returncode == 0, third.stderr
    final = store.get("run-process")
    assert final["status"] == "completed"
    assert final["current_chapter"] == 4
    assert final["counts"]["formal"] == 3
    assert final["recovery"]["restart_count"] >= 2
    assert final["finalization"]["status"] == "done"
    calls = [json.loads(line) for line in (tmp_path / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [item["chapter"] for item in calls] == [1, 1, 2, 2, 3]
    assert len({item["pid"] for item in calls}) == 3
    assert (tmp_path / "finalized.json").exists()
