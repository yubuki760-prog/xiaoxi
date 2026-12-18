"""章节事件的能力传播必须保留真实 delivered/skipped/failed 回执。"""
from core.ai_controller_event_governance_mixin import AIEventGovernanceMixin


class _Hub:
    def __init__(self, receipt):
        self.receipt = receipt
        self.calls = []

    def propagate_context(self, **kwargs):
        self.calls.append(kwargs)
        return self.receipt


class _Host(AIEventGovernanceMixin):
    def __init__(self, receipt):
        self.association_hub = _Hub(receipt)
        self.logs = []

    def _log(self, message, level="INFO"):
        self.logs.append((level, message))


def test_skipped_context_targets_are_visible_not_counted_as_delivered():
    host = _Host({"delivered": [], "skipped": ["quality_inspector"], "failed": []})
    host._on_chapter_generated_event(chapter_num=1, content_summary="摘要")
    assert host._last_context_propagation["skipped"] == ["quality_inspector"]
    assert "skipped=['quality_inspector']" in host.logs[-1][1]
    assert host.logs[-1][0] == "DEBUG"


def test_progress_tracker_receives_accepted_event_idempotently(tmp_path, monkeypatch):
    from core import progress_tracker as module

    monkeypatch.setattr(module, "TASK_TRACKING_DIR", str(tmp_path))
    tracker = module.ProgressTracker(log_callback=lambda *_a, **_k: None)
    tracker.create_progress_record({"task_id": "task-1", "total_chapters": 8})
    payload = {
        "chapter_num": 1, "task_id": "task-1", "project_dir": "project-a",
        "content_hash": "hash-a", "event_id": "event-a",
        "content_summary": "真实摘要", "summary_status": "actual_chapter_summary",
    }
    first = tracker.receive_context(context_type="chapter_generated", context_data=payload,
                                    source_module="chapter_generator")
    second = tracker.receive_context(context_type="chapter_generated", context_data=payload,
                                     source_module="chapter_generator")
    assert first["accepted"] is True and second["duplicate"] is True
    progress = tracker.get_progress("task-1")
    receipts = progress["context_receipts"]
    assert len(receipts) == 1
    assert receipts[0]["event_id"] == "event-a"
    assert progress["completed_chapters"] == 0

    other = tracker.receive_context(
        context_type="chapter_generated",
        context_data={**payload, "task_id": "other-task"}, source_module="chapter_generator",
    )
    assert other["accepted"] is False
    assert tracker.get_progress("other-task") is None


def test_failed_context_propagation_is_warn_visible():
    host = _Host({"delivered": [], "skipped": [], "failed": ["progress_tracker"]})
    host._on_chapter_generated_event(chapter_num=1)
    assert host._last_context_propagation["failed"] == ["progress_tracker"]
    assert host.logs[-1][0] == "WARN"
