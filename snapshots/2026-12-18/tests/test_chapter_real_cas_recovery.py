"""真实 CAS、拒绝候选恢复与 arc 审计回归；由原文件原样外移。"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from core.chapter_state_store import ChapterStateStore
from tests.test_chapter_application_service import _host

def test_real_cas_accept_and_same_content_replay_are_idempotent(tmp_path):
    from core.project_layout import ProjectLayout

    env = _host(tmp_path)
    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    first = env.service.generate_chapter(1, mode="rewrite")
    second = env.service.generate_chapter(1, mode="rewrite")
    store = ChapterStateStore(tmp_path)
    state = store.load(1)

    assert first.ok is True
    assert second.ok is True
    assert second.replayed is True
    assert state.accepted_hash
    assert state.source_status == "accepted_ai"
    assert len(env.tracker.calls) == 1
    assert len(env.subscriber.calls) == 1
    assert len(env.bus.events) == 2


def test_real_rejected_rewrite_restores_previous_accepted_body(tmp_path):
    from core.chapter_generation_commit import commit_generated_chapter
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧正式稿", task_id="task-1")
    accepted = commit_generated_chapter(
        str(tmp_path), {"task_id": "task-1"}, 1, "旧正式稿",
        passed=True, quality_status="passed", operation_id="old-accept",
        explicit_rewrite=True,
    )
    assert accepted["accepted"] is True
    env = _host(tmp_path, content="被拒新稿", inspection={
        "passed": False, "score": 20, "issues": ["硬伤"],
    })

    result = env.service.generate_chapter(1, mode="rewrite")

    assert result.ok is False
    body_path = layout.chapter_text_path(1)
    from pathlib import Path

    assert Path(body_path).read_text(encoding="utf-8-sig") == "旧正式稿"
    assert store.load(1).accepted_hash == accepted["content_hash"]
    assert env.tracker.calls[-1]["success"] is False


def test_real_rejected_first_candidate_closes_quality_without_accepting(tmp_path):
    from types import SimpleNamespace

    from core.chapter_generation_commit import commit_generated_chapter
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, task_id="task-1")
    decision = SimpleNamespace(
        passed=False, quality_status="needs_review", score=87.0,
        disposition=SimpleNamespace(value="retried"),
    )

    result = commit_generated_chapter(
        str(tmp_path), {"task_id": "task-1"}, 1, "未通过的新稿",
        decision, quality_status="needs_review", score=87.0,
        disposition="retried", operation_id="rejected-run",
        explicit_rewrite=True,
    )

    state = store.load(1)
    assert result["accepted"] is False
    assert state.accepted_hash == ""
    assert state.source_status == "candidate"
    assert state.quality_status == "needs_review"
    assert state.score == 87.0
    assert state.disposition == "retried"
    assert state.lease_owner == ""
    assert state.lease_expires_at == ""
    assert state.candidate_hash
    assert state.history[-1]["reason"] == "rejected_candidate_closed"


def test_recover_stale_rejected_candidate_uses_matching_quality_evidence(tmp_path):
    import json
    from pathlib import Path
    from datetime import datetime, timedelta

    from core.chapter_generation_commit import commit_generated_chapter
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, task_id="task-1")
    content = "旧进程留下的失败候选"
    rejected = commit_generated_chapter(
        str(tmp_path), {"task_id": "task-1"}, 1, content,
        passed=False, quality_status="needs_review", score=87.0,
        disposition="retried", operation_id="old-worker", explicit_rewrite=True,
    )
    assert rejected["accepted"] is False
    # 模拟旧版本进程：候选和租约已落盘，但质量轴仍停在 generating。
    state = store.load(1)
    state.quality_status = "generating"
    state.score = None
    state.lease_owner = "dead-worker"
    state.lease_expires_at = (datetime.now() - timedelta(minutes=1)).isoformat()
    store._save_next_version(state)
    report = Path(layout.chapter_dir(1)) / "质检报告.json"
    report.write_text(json.dumps({
        "scores": {"score": 87.0, "passed": False, "quality_status": "partial"},
    }), encoding="utf-8")

    result = store.recover_chapter(1)

    recovered = store.load(1)
    assert result["action"] == "rejected_candidate_closed"
    assert recovered.accepted_hash == ""
    assert recovered.source_status == "candidate"
    assert recovered.quality_status == "needs_review"
    assert recovered.score == 87.0
    assert recovered.lease_owner == ""


def test_undated_old_report_cannot_close_newer_candidate(tmp_path):
    import os
    from datetime import datetime, timedelta

    from core.chapter_generation_commit import commit_generated_chapter
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, task_id="task-1")
    commit_generated_chapter(
        str(tmp_path), {"task_id": "task-1"}, 1, "新候选",
        passed=False, quality_status="needs_review", score=87.0,
        operation_id="new-worker", explicit_rewrite=True,
    )
    state = store.load(1)
    state.quality_status = "generating"
    state.lease_owner = "dead-worker"
    state.lease_expires_at = (datetime.now().astimezone() - timedelta(minutes=1)).isoformat()
    store._save_next_version(state)
    report = Path(layout.chapter_dir(1)) / "质检报告.json"
    report.write_text(json.dumps({"scores": {"score": 40, "passed": False}}), encoding="utf-8")
    old_time = store.candidate_path(1, state.candidate_hash).stat().st_mtime - 120
    os.utime(report, (old_time, old_time))
    assert store.recover_chapter(1)["action"] == "regenerate_required"
    assert store.load(1).quality_status == "generating"


def test_arc_rejected_result_commits_state_and_latest_quality_audit(tmp_path):
    from types import SimpleNamespace

    from core.arc_chapter_rewrite import rejected_arc_result
    from core.project_layout import ProjectLayout

    layout = ProjectLayout(str(tmp_path))
    layout.ensure_chapter_workspace(1)
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, task_id="task-1")
    host = SimpleNamespace(_log=lambda *a, **k: None)
    plan = {"task_id": "task-1", "project_dir": str(tmp_path)}
    inspection = {
        "issues": ["真实未通过项"], "coverage": 0.92, "score_basis": "partial",
        "source_hash": "",
    }
    decision = SimpleNamespace(
        passed=False, score=87.0, quality_status="needs_review",
        coverage=0.92, unverified=[], disposition=SimpleNamespace(value="retried"),
        as_dict=lambda: {},
    )

    result = rejected_arc_result(plan, 1, "弧路径失败新稿", inspection, decision, [])

    state = store.load(1)
    assert result["candidate_preserved"] is True
    assert result["commit"]["accepted"] is False
    assert state.accepted_hash == ""
    assert state.quality_status == "needs_review"
    assert state.score == 87.0
    assert state.candidate_hash
    report_path = Path(layout.chapter_dir(1)) / "质检报告.json"
    assert report_path.is_file()
    report = json.loads(report_path.read_text(encoding="utf-8"))
    assert report["scores"]["score"] == 87.0
    assert report["scores"]["source_hash"] == state.candidate_hash


def test_book_run_gateway_loads_outline_after_successful_generation(tmp_path):
    from core.chapter_quality_gateway import ChapterQualityGateway

    env = _host(tmp_path)
    calls = []
    env.host._gcb_build_outline_context = lambda task_id, plan: calls.append(task_id) or {
        "chapters": [{"chapter_num": 1}],
    }
    gateway = ChapterQualityGateway(env.host, env.plan, chapter=1)

    outcome = gateway.generate_and_inspect()

    assert outcome["success"] is True
    assert calls == ["task-1"]
    assert env.host.quality_inspector.calls[0]["outline_data"]["chapters"]


def test_direct_persistence_event_does_not_run_subscriber_twice(tmp_path, monkeypatch):
    from core.chapter_persistence_subscriber import ChapterPersistenceSubscriber

    subscriber = ChapterPersistenceSubscriber(str(tmp_path))
    calls = []
    monkeypatch.setattr(
        subscriber.ppm, "commit_chapter_files",
        lambda files: calls.append(files) or True,
    )

    handled = ChapterPersistenceSubscriber.on_chapter_generated(
        subscriber, chapter_num=1, content="新稿", persistence="direct",
        project_dir=str(tmp_path), event_id="event-1",
    )

    assert handled is True
    assert calls == []
