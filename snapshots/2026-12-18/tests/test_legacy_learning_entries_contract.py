"""最早批次学习入口与当前会话/插件契约的一致性回归。"""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _load(rel: str, name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / rel)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_news_worker_uses_unified_run_and_reports_knowledge_index(monkeypatch):
    module = _load("xiaoxi_visible_news_learning.py", "legacy_news_entry")
    events = []

    class Learner:
        def run(self, **kwargs):
            events.append(("run", kwargs))
            return {"duration_seconds": 1, "item_count": 2, "source_count": 1,
                    "error_count": 0, "cycle_count": 1, "knowledge_indexed_count": 2,
                    "knowledge_index_total": 2, "learned_items": []}

    window = object.__new__(module.VisibleNewsLearningWindow)
    window.learner = Learner()
    window.events = type("Events", (), {"put": lambda self, item: events.append(("event", item))})()
    window.worker_done = False
    window._worker()

    run_call = next(item for item in events if item[0] == "run")
    assert run_call[1]["duration_seconds"] == module.DURATION_SECONDS
    assert any("知识入库" in str(item) for kind, item in events if kind == "event")
    assert ("done", None) in [item for kind, item in events if kind == "event"]
    assert window.worker_done is False


def test_video_worker_only_emits_events_and_completes(monkeypatch):
    module = _load("xiaoxi_visible_video_watching.py", "legacy_video_entry")
    events = []

    class Session:
        report_md_path = ROOT / "logs" / "video_watching_session_report.md"

        def clear_stop(self):
            events.append("clear")

        def run(self, videos, **kwargs):
            events.append(("run", len(videos), kwargs))
            return {"success": True, "completed_count": 1, "paused": False}

    app = object.__new__(module.XiaoxiVisibleVideoWatchingApp)
    app.session = Session()
    app.source_report = ROOT / "tests" / "fixtures" / "videos.json"
    app.worker_done = False
    app.events = type("Events", (), {"put": lambda self, item: events.append(item)})()
    monkeypatch.setattr(module, "load_videos_from_report", lambda path: [{"title": "v"}])

    app._run_session(1)

    assert events[0] == "clear"
    run_call = next(item for item in events if item[0] == "run")
    assert run_call[1] == 1
    assert run_call[2]["max_items"] == 1
    assert run_call[2]["source_page"] == str(app.source_report)
    assert ("done", None) in events
    assert app.worker_done is False  # worker 只投递完成事件，UI 线程负责更新


def test_video_start_rejects_second_worker():
    module = _load("xiaoxi_visible_video_watching.py", "legacy_video_entry_start")
    app = object.__new__(module.XiaoxiVisibleVideoWatchingApp)
    app.worker_thread = type("Thread", (), {"is_alive": lambda self: True})()
    app.source_report = Path(__file__)
    messages = []
    app._reject_busy = lambda: messages.append("busy")

    app.start()

    assert messages == ["busy"]
