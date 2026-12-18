"""accepted 总线事件不得把正文节选传播为章节事实摘要。"""
from __future__ import annotations

import types

from core.chapter_accepted_effects import publish_accepted_events


class _Bus:
    def __init__(self):
        self.events = []

    def publish(self, name, **payload):
        self.events.append((name, payload))


def _service(tmp_path, bus):
    controller = types.SimpleNamespace(event_bus=bus)
    return types.SimpleNamespace(
        controller=controller,
        task_id="task-summary",
        task_plan={"project_dir": str(tmp_path)},
    )


def _publish(tmp_path, summary, provenance=""):
    from core.chapter_state_store import ChapterStateStore

    bus = _Bus()
    service = _service(tmp_path, bus)
    content = "沈砚秋拆开芯片并确认了内鬼的身份。" * 12
    generation = {"summary": summary, "summary_status": provenance}
    decision = types.SimpleNamespace(
        quality_status="passed", disposition=types.SimpleNamespace(value="passed"),
        passed=True, score=88, coverage=0.9, unverified=[], score_basis="full",
    )
    commit = {"content_hash": "hash-summary", "event_id": "evt-summary", "state_version": 1}
    original_load = ChapterStateStore.load
    original_mark = ChapterStateStore.mark_event_published
    ChapterStateStore.load = lambda self, chapter: types.SimpleNamespace(  # type: ignore[method-assign]
        published_events={},
    )
    ChapterStateStore.mark_event_published = lambda *args, **kwargs: None  # type: ignore[method-assign]
    try:
        publish_accepted_events(service, 1, content, generation, commit, decision=decision)
    finally:
        ChapterStateStore.load = original_load
        ChapterStateStore.mark_event_published = original_mark
    return bus


def test_body_excerpt_is_not_published_as_summary(tmp_path):
    body = "沈砚秋拆开芯片并确认了内鬼的身份。" * 12
    bus = _publish(tmp_path, body[:150] + "…")
    generated = next(payload for name, payload in bus.events if name == "chapter.generated")
    assert generated["content_summary"] == ""
    assert generated["summary_status"] == "content_excerpt_pending_rebuild"


def test_explicit_actual_summary_keeps_provenance(tmp_path):
    bus = _publish(
        tmp_path, "沈砚秋修复芯片并确认内鬼身份。", "actual_chapter_summary",
    )
    generated = next(payload for name, payload in bus.events if name == "chapter.generated")
    assert generated["content_summary"] == "沈砚秋修复芯片并确认内鬼身份。"
    assert generated["summary_status"] == "actual_chapter_summary"
