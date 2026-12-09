"""章节全局事件的项目归属与订阅生命周期。"""
from __future__ import annotations

import pytest

from core import chapter_persistence_subscriber as module


class Bus:
    def __init__(self):
        self.callbacks = []

    def subscribe(self, event, callback):
        self.callbacks.append((event, callback))

    def unsubscribe(self, event, callback):
        self.callbacks = [item for item in self.callbacks if item[1] != callback]
        return True


@pytest.fixture(autouse=True)
def clear_subscribers():
    module._subscribers.clear()
    yield
    module._subscribers.clear()


def _subscriber(tmp_path, name, monkeypatch):
    path = tmp_path / name
    path.mkdir()
    sub = module.ChapterPersistenceSubscriber(str(path))
    monkeypatch.setattr(sub.layout, "ensure_base_tree", lambda: None)
    return sub, path.resolve()


def test_unscoped_event_rejected_before_state_guard(tmp_path, monkeypatch):
    sub, _ = _subscriber(tmp_path, "a", monkeypatch)
    calls = []

    class Guard:
        def preflight_event(self, *args, **kwargs):
            calls.append("guard")
            return "state_unavailable"

    monkeypatch.setattr(sub, "_state_guard", Guard(), raising=False)
    result = sub.on_bus_event(chapter_num=1, content="正文")
    assert result is False
    assert calls == []
    assert sub.unmapped_events == 1


def test_wrong_project_ignored_and_correct_project_passes_ownership(tmp_path, monkeypatch):
    sub, project_a = _subscriber(tmp_path, "a", monkeypatch)
    calls = []

    class Guard:
        def preflight_event(self, *args, **kwargs):
            calls.append("guard")
            return "state_unavailable"

    monkeypatch.setattr(sub, "_state_guard", Guard(), raising=False)
    assert sub.on_bus_event(
        chapter_num=1, content="正文", project_dir=str(tmp_path / "b")
    ) is True
    assert calls == []
    assert sub.on_bus_event(
        chapter_num=1, content="正文", project_dir=str(project_a)
    ) is False
    assert calls == ["guard"]


def test_deactivated_subscriber_ignores_events_and_register_is_idempotent(tmp_path, monkeypatch):
    bus = Bus()
    project = tmp_path / "a"
    project.mkdir()
    first = module.register(bus, str(project))
    second = module.register(bus, str(project))
    assert first is second
    assert len(bus.callbacks) == 1
    first.deactivate()
    assert first.active is False
    assert bus.callbacks == []
    assert first.on_chapter_generated(chapter_num=1, content="正文") is True

    third = module.register(bus, str(project))
    assert third is not first
    assert third.active is True
    assert len(bus.callbacks) == 1


def test_summary_rebuild_receipt_only_for_current_accepted_hash(tmp_path, monkeypatch):
    from core.chapter_state_store import ChapterStateStore

    sub, project = _subscriber(tmp_path, "summary", monkeypatch)
    store = ChapterStateStore(project)
    legacy = store.initialize_legacy(1, "旧稿")
    running = store.start_run(
        1, expected_version=legacy.version, run_id="r1", fencing_token="f1", lease_seconds=600,
    )
    candidate = store.write_candidate(
        1, expected_version=running.version, run_id="r1", fencing_token="f1", content="新正文",
    )
    accepted = store.commit_candidate(
        1, expected_version=candidate.version, run_id="r1", fencing_token="f1",
        content_hash=candidate.candidate_hash, quality_status="passed", accepted_by="user",
    )
    store.install_projections(1, content_hash=accepted.accepted_hash)
    # 生产链先提交六件套，再给摘要回执；这里补齐带当前 content_hash 的 chapter JSON。
    assert sub.ppm.commit_chapter_files([
        (sub.layout.chapter_json_path(1), module.build_chapter_json(
            chapter_num=1, title="第一章", summary="按新正文重建的摘要", content="新正文",
        )),
    ])

    sub._mark_summary_rebuilt(1, content="新正文", summary="按新正文重建的摘要")
    statuses = {item["target"]: item["status"] for item in store.load(1).derived_invalidations}
    assert statuses["summary"] == "current"
    assert statuses["facts"] != "current" and statuses["audit"] != "current"

    state = store.load(1)
    state.derived_invalidations = [
        dict(item, status="stale" if item["target"] == "summary" else item["status"])
        for item in state.derived_invalidations
    ]
    state.derived_projection_status = "partial"
    store._save_next_version(state)

    sub._mark_summary_rebuilt(1, content="旧事件正文", summary="迟到旧摘要")
    statuses = {item["target"]: item["status"] for item in store.load(1).derived_invalidations}
    assert statuses["summary"] == "stale"
    sub._mark_summary_rebuilt(1, content="新正文", summary="")
    statuses = {item["target"]: item["status"] for item in store.load(1).derived_invalidations}
    assert statuses["summary"] == "stale"


def test_switch_project_deactivates_previous_subscriber(tmp_path, monkeypatch):
    bus = Bus()
    a = tmp_path / "a"
    b = tmp_path / "b"
    a.mkdir()
    b.mkdir()
    sub_a = module.register(bus, str(a))
    sub_b = module.register(bus, str(b), deactivate_others=True)
    assert sub_a.active is False
    assert sub_b.active is True
    assert len(bus.callbacks) == 1
