"""批量自然阅读的单章失败必须显式部分完成，坏报告编码只跳过该文件。"""
from __future__ import annotations

from core.prose_reading_app import ReadingApplicationService
from core.prose_reading_panel import ReadingPanel


def _service(tmp_path, cold_read):
    return ReadingApplicationService(
        tmp_path, chapter=1, cold_read_call=cold_read, rebuild_projections=False,
        chapter_texts={1: "第一章正文。", 2: "第二章正文。", 3: "第三章正文。"},
    )


def _confirmation(panel):
    view = panel.render(None, batch={
        "batch_id": "b-partial", "chapters": [1, 2, 3],
        "max_calls": 3, "running": False,
    })
    return view["actions"][0]


def test_batch_failure_is_partial_cached_and_replayed(tmp_path):
    def cold_read(request, **_kwargs):
        if request.chapter == 2:
            raise RuntimeError("model unavailable")
        return {"status": "no_findings", "evaluated": True, "findings": []}

    service = _service(tmp_path, cold_read)
    panel = ReadingPanel("第一章正文。", chapter=1)
    command = _confirmation(panel)
    args = (panel, command["command_id"], command["payload"])
    result = service.dispatch(*args)
    assert result["status"] == "batch_partial"
    assert result["completed"] == 2
    assert result["failed"] == 1
    assert result["errors"] == [{"chapter": 2, "error": "model unavailable"}]
    assert command["command_id"] in service._completed

    replay = service.dispatch(*args)
    assert replay["idempotent_replay"] is True
    assert replay["failed"] == 1
    assert "b-partial" not in service._stop_events


def test_bad_report_encoding_is_skipped(tmp_path):
    service = _service(tmp_path, lambda *_a, **_k: {})
    root = service._revision_root()
    root.mkdir(parents=True)
    (root / "bad.json").write_bytes(b"\xff\xfe\x00bad")
    (root / "good.json").write_text('{"candidate_hash": "ok"}', encoding="utf-8")
    assert [item["candidate_hash"] for item in service._reports()] == ["ok"]
