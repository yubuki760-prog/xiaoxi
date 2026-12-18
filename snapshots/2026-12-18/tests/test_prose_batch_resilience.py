"""阅读批次确认、部分失败、坏报告与中途停止回归；由原文件原样外移。"""
from __future__ import annotations

import threading

from core.prose_reading_app import ReadingApplicationService
from core.prose_reading_panel import ReadingPanel
from tests.test_prose_reading_app import TEXT, _accepted_project, _action


def test_batch_executes_only_confirmed_scope_and_stops(tmp_path):
    _accepted_project(tmp_path)
    requests = []

    def cold_read(request, **kwargs):
        requests.append(request.chapter)
        return {"status": "no_findings", "evaluated": True, "findings": []}

    service = ReadingApplicationService(
        tmp_path, chapter=1, cold_read_call=cold_read,
        chapter_texts={1: TEXT, 2: "第二章正文。", 3: "第三章正文。"},
    )
    panel = ReadingPanel(TEXT, chapter=1)
    batch = {"batch_id": "b1", "chapters": [1, 2, 3], "max_calls": 3,
             "running": False, "confirmed": False}
    view = panel.render(None, batch=batch)
    confirm = _action(view, "confirm_batch")
    result = service.dispatch(panel, confirm["command_id"], confirm["payload"])
    assert result["status"] == "batch_completed"
    assert requests == [1, 2, 3]
    assert result["completed"] == 3
    assert "b1" not in service._stop_events

    stop_view = panel.render(None, batch={**batch, "confirmed": True, "running": True})
    stop = _action(stop_view, "stop_batch")
    stopped = service.dispatch(panel, stop["command_id"], stop["payload"])
    assert stopped["status"] == "stop_requested"


def test_batch_chapter_failure_is_partial_and_continues(tmp_path):
    _accepted_project(tmp_path)

    def cold_read(request, **_kwargs):
        if request.chapter == 2:
            raise RuntimeError("model unavailable")
        return {"status": "no_findings", "evaluated": True, "findings": []}

    service = ReadingApplicationService(
        tmp_path, chapter=1, cold_read_call=cold_read,
        chapter_texts={1: TEXT, 2: "第二章正文。", 3: "第三章正文。"},
    )
    panel = ReadingPanel(TEXT, chapter=1)
    batch = {"batch_id": "b-partial", "chapters": [1, 2, 3], "max_calls": 3, "running": False}
    view = panel.render(None, batch=batch)
    confirm = _action(view, "confirm_batch")
    result = service.dispatch(panel, confirm["command_id"], confirm["payload"])
    assert result["status"] == "batch_partial"
    assert result["completed"] == 2
    assert result["failed"] == 1
    assert result["errors"] == [{"chapter": 2, "error": "model unavailable"}]
    assert "b-partial" not in service._stop_events


def test_bad_report_encoding_is_skipped(tmp_path):
    service = ReadingApplicationService(tmp_path, chapter=1, rebuild_projections=False)
    root = service._revision_root()
    root.mkdir(parents=True)
    (root / "bad.json").write_bytes(b"\xff\xfe\x00bad")
    (root / "good.json").write_text('{"candidate_hash": "ok"}', encoding="utf-8")
    assert [item["candidate_hash"] for item in service._reports()] == ["ok"]


def test_stop_during_inflight_chapter_skips_remaining_scope(tmp_path):
    _accepted_project(tmp_path)
    entered = threading.Event()
    release = threading.Event()
    requested: list[int] = []

    def cold_read(request, **kwargs):
        requested.append(request.chapter)
        if request.chapter == 1:
            entered.set()
            assert release.wait(timeout=3)
        return {"status": "no_findings", "evaluated": True, "findings": []}

    service = ReadingApplicationService(
        tmp_path, chapter=1, cold_read_call=cold_read,
        chapter_texts={1: TEXT, 2: "第二章正文。", 3: "第三章正文。"},
    )
    panel = ReadingPanel(TEXT, chapter=1)
    batch = {"batch_id": "b-midstop", "chapters": [1, 2, 3], "max_calls": 3,
             "running": False, "confirmed": False}
    confirmation = panel.render(None, batch=batch)
    confirm = _action(confirmation, "confirm_batch")
    worker_panel = ReadingPanel(TEXT, chapter=1)
    worker_panel.view = confirmation
    outcome: list[dict] = []
    worker = threading.Thread(
        target=lambda: outcome.append(service.dispatch(
            worker_panel, confirm["command_id"], confirm["payload"],
        )),
    )
    try:
        worker.start()
        assert entered.wait(timeout=1)
        running = panel.render(None, batch={**batch, "confirmed": True, "running": True})
        stop = _action(running, "stop_batch")
        stopped = service.dispatch(panel, stop["command_id"], stop["payload"])
        assert stopped["status"] == "stop_requested"
        assert "下一章开始前" in stopped["message"]
    finally:
        release.set()
        worker.join(timeout=3)
    assert not worker.is_alive()
    assert outcome[0]["status"] == "batch_stopped"
    assert outcome[0]["completed"] == 1
    assert requested == [1]
    assert panel.text == TEXT
