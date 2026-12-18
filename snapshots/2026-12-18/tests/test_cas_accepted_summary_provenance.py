"""只有当前 CAS accepted 事件可恢复本章事实摘要。"""
from __future__ import annotations

from types import SimpleNamespace

from core.chapter_persistence_service import ChapterPersistenceSubscriber


class _Store:
    def __init__(self, processed):
        self.state = SimpleNamespace(
            accepted_hash="body-hash", processed_events=processed,
        )

    def load(self, chapter_num):
        assert chapter_num == 1
        return self.state

    def mark_event_processed(self, *args, **kwargs):
        """满足订阅器状态存储协议，避免被替换成真实 ChapterStateStore。"""


def _subscriber(tmp_path, processed):
    subscriber = ChapterPersistenceSubscriber.__new__(ChapterPersistenceSubscriber)
    subscriber.project_path = str(tmp_path)
    subscriber._state_guard = _Store(processed)
    return subscriber


def test_cas_accepted_event_promotes_hash_matched_summary(tmp_path):
    subscriber = _subscriber(tmp_path, {"accepted-event": "accepted-event:accepted"})

    assert subscriber._cas_accepted_summary_status(
        1, "accepted-event", "body-hash", "hash_matched_summary",
    ) == "actual_chapter_summary"


def test_ordinary_hash_matched_event_keeps_unverified_summary(tmp_path):
    subscriber = _subscriber(tmp_path, {})

    assert subscriber._cas_accepted_summary_status(
        1, "ordinary-event", "body-hash", "hash_matched_summary",
    ) == "hash_matched_summary"
