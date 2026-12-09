"""Task13：章节生成、质量、提交、六件套与进度的唯一编排链。"""

from __future__ import annotations

from types import SimpleNamespace

import pytest

from core.chapter_application_service import ChapterApplicationService
from core.chapter_state_store import ChapterStateStore


class _Generator:
    def __init__(self, content: str = "新稿正文") -> None:
        self.content = content
        self.calls: list[dict] = []

    def generate_chapter(self, **kwargs):
        self.calls.append(kwargs)
        return {
            "success": True,
            "content": self.content,
            "filepath": "",
            "summary": "本章摘要",
            "title": "第一章",
        }


class _Inspector:
    def __init__(self, inspection: dict | None = None) -> None:
        self.inspection = inspection or {"passed": True, "score": 88, "issues": []}
        self.calls: list[dict] = []

    def inspect_chapter(self, **kwargs):
        self.calls.append(kwargs)
        return dict(self.inspection)


class _Tracker:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def update_progress(self, **kwargs):
        self.calls.append(kwargs)
        return True


class _Errors:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    def record_error(self, **kwargs):
        self.calls.append(kwargs)
        return "error-1"


class _Subscriber:
    def __init__(self, project_dir=None) -> None:
        self.calls: list[dict] = []
        self.project_dir = project_dir

    def on_chapter_generated(self, **kwargs):
        self.calls.append(kwargs)
        event_id = str(kwargs.get("event_id") or "")
        if self.project_dir and event_id:
            # 与真实 ChapterPersistenceSubscriber 一致：成功处理后写消费回执。
            ChapterStateStore(self.project_dir).mark_event_processed(
                int(kwargs["chapter_num"]), event_id,
            )
        return True


class _Bus:
    def __init__(self) -> None:
        self.events: list[tuple[str, dict]] = []

    def publish(self, name, **payload):
        self.events.append((name, payload))


def _host(tmp_path, *, inspection=None, content="新稿正文"):
    generator = _Generator(content)
    tracker = _Tracker()
    errors = _Errors()
    subscriber = _Subscriber(tmp_path)
    bus = _Bus()
    host = SimpleNamespace(
        chapter_generator=generator,
        quality_inspector=_Inspector(inspection),
        progress_tracker=tracker,
        error_handler=errors,
        event_bus=bus,
        _log=lambda *args, **kwargs: None,
    )
    plan = {"task_id": "task-1", "project_dir": str(tmp_path), "total_chapters": 1}
    service = ChapterApplicationService(host, plan, subscriber=subscriber)
    return SimpleNamespace(
        service=service, host=host, plan=plan, generator=generator,
        tracker=tracker, errors=errors, subscriber=subscriber, bus=bus,
    )


def _commit_spy(service, replies):
    commits: list[dict] = []

    def commit(project_dir, task_plan, chapter, content, decision=None, **kwargs):
        commits.append({
            "chapter": chapter, "content": content, "decision": decision,
            "passed": kwargs.get("passed"),
        })
        return replies[len(commits) - 1]

    service.commit = commit
    return commits


def _accepted_env(tmp_path):
    env = _host(tmp_path)
    commits = _commit_spy(env.service, [{
        "accepted": True, "idempotent_replay": False,
        "content_hash": "hash-1", "state_version": 3,
    }])
    result = env.service.generate_chapter(1)
    return env, commits, result


def test_accepted_chapter_result_and_commit(tmp_path):
    _env, commits, result = _accepted_env(tmp_path)

    assert result.ok is True
    assert result.action == "ok"
    assert result.row["success"] is True
    assert result.row["final_score"] == 88.0
    assert len(commits) == 1
    assert commits[0]["content"] == "新稿正文"
    assert commits[0]["decision"].passed is True


def test_accepted_chapter_writes_artifacts_and_progress_once(tmp_path):
    env, _commits, result = _accepted_env(tmp_path)

    assert result.ok is True
    assert len(env.subscriber.calls) == 1
    assert env.subscriber.calls[0]["content"] == "新稿正文"
    assert env.subscriber.calls[0]["quality"]["passed"] is True
    assert len(env.tracker.calls) == 1
    assert env.tracker.calls[0]["success"] is True
    assert env.tracker.calls[0]["chapter_summary"] == "本章摘要"
    assert env.tracker.calls[0]["quality_status"] == "passed"


def test_accepted_chapter_publishes_versioned_idempotent_event(tmp_path):
    env, _commits, result = _accepted_env(tmp_path)

    assert result.ok is True
    assert [name for name, _payload in env.bus.events] == [
        "chapter.generated", "chapter.completed",
    ]
    payload = env.bus.events[0][1]
    assert payload["content_hash"] == "hash-1"
    assert payload["state_version"] == 3
    assert payload["event_id"].endswith(":hash-1")
    assert payload["persistence"] == "direct"


def _rejected_env(tmp_path):
    inspection = {"passed": False, "score": 20, "issues": ["硬伤"]}
    env = _host(tmp_path, inspection=inspection)
    commits = _commit_spy(env.service, [{"accepted": False}])
    result = env.service.generate_chapter(1)
    return env, commits, result


def test_rejected_chapter_commits_quality_disposition(tmp_path):
    _env, commits, result = _rejected_env(tmp_path)

    assert result.ok is False
    assert result.error_type == "quality_not_accepted"
    assert result.generation_res["candidate_path"]
    assert len(commits) == 1
    assert commits[0]["decision"].passed is False
    assert commits[0]["passed"] is False


def test_rejected_chapter_audits_without_formal_artifacts(tmp_path):
    env, _commits, result = _rejected_env(tmp_path)

    assert result.ok is False
    assert [call["content"] for call in env.subscriber.calls] == [""]
    assert env.subscriber.calls[0]["quality"]["passed"] is False
    assert env.tracker.calls[-1]["success"] is False
    assert env.tracker.calls[-1]["quality_status"] == "needs_review"
    assert len(env.errors.calls) == 1
    assert env.errors.calls[0]["error_type"] == "quality_not_accepted"


def test_commit_failure_is_not_success_and_skips_artifacts_and_lore(tmp_path):
    env = _host(tmp_path)
    service, tracker, errors, subscriber = (
        env.service, env.tracker, env.errors, env.subscriber,
    )
    service.commit = lambda *args, **kwargs: {
        "accepted": False, "error_type": "effect_conflict",
    }
    lore: list[tuple] = []
    service.on_accepted = lambda *args: lore.append(args)

    result = service.generate_chapter(1)

    assert result.ok is False
    assert result.error_type == "effect_conflict"
    assert result.row["success"] is False
    assert subscriber.calls == []
    assert lore == []
    assert tracker.calls[-1]["success"] is False
    assert tracker.calls[-1]["error"] == "effect_conflict"
    assert len(errors.calls) == 1


def test_idempotent_accepted_replay_does_not_repeat_progress_or_lore(tmp_path):
    env = _host(tmp_path)
    service, tracker, subscriber, bus = (
        env.service, env.tracker, env.subscriber, env.bus,
    )
    replies = iter([
        {"accepted": True},
        {"accepted": True, "idempotent_replay": True},
    ])
    service.commit = lambda *args, **kwargs: next(replies)
    lore: list[tuple] = []
    service.on_accepted = lambda *args: lore.append(args)

    first = service.generate_chapter(1)
    second = service.generate_chapter(1)

    assert first.ok is True
    assert second.ok is True
    assert second.replayed is True
    assert len(tracker.calls) == 1
    assert len(subscriber.calls) == 1
    assert len(lore) == 1
    assert len(bus.events) == 2


def test_existing_user_modification_blocks_before_generation_and_commit(tmp_path):
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="用户正文", task_id="task-1")
    state = store.load(1)
    state.mark_locally_modified("f" * 64, expected_version=state.version)
    store._save_next_version(state)
    env = _host(tmp_path)
    service, generator, tracker, subscriber = (
        env.service, env.generator, env.tracker, env.subscriber,
    )

    result = service.generate_chapter(1)

    assert result.ok is False
    assert result.error_type == "external_modification"
    assert generator.calls == []
    assert subscriber.calls == []
    assert tracker.calls[-1]["success"] is False


def test_legacy_chapter_requires_explicit_rewrite_for_all_entry_modes(tmp_path):
    store = ChapterStateStore(tmp_path)
    store.migrate_existing_chapter(1, fallback_content="旧稿", task_id="task-1")
    env = _host(tmp_path)
    service, generator = env.service, env.generator

    implicit = service.generate_chapter(1, mode="continue")
    explicit = service.generate_chapter(1, mode="rewrite", explicit_rewrite=True)

    assert implicit.error_type == "legacy_requires_explicit_rewrite"
    assert explicit.ok is True
    assert len(generator.calls) == 1


@pytest.mark.parametrize("mode", ["single", "batch", "continue", "rewrite"])
def test_all_entry_modes_share_result_quality_and_progress(tmp_path, mode):
    env = _host(tmp_path)
    env.plan["force_overwrite"] = mode == "rewrite"
    commits = _commit_spy(env.service, [{"accepted": True}])

    result = env.service.generate_chapter(1, mode=mode)

    assert result.ok is True
    assert result.row["quality_status"] == "passed"
    assert len(commits) == 1
    assert len(env.subscriber.calls) == 1
    assert len(env.tracker.calls) == 1
    assert env.tracker.calls[0]["success"] is True
    assert len(env.generator.calls) == 1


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
