"""外部事件 inbox 的失败行不得在 drain 后静默丢失。"""
from __future__ import annotations

import json

from core.daily_behavior_recorder import DailyBehaviorRecorder


def _payload(content: str) -> dict[str, str]:
    return {"source": "test", "type": "event", "content": content}


def test_failed_event_is_retained_and_can_be_retried(tmp_path):
    recorder = DailyBehaviorRecorder(tmp_path)
    inbox = recorder.data_dir / "external_event_inbox.jsonl"
    inbox.write_text(
        json.dumps(_payload("ok"), ensure_ascii=False) + "\n"
        + json.dumps(_payload("boom"), ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    original = recorder.record_external_event

    def fail_boom(*args, **kwargs):
        if kwargs.get("content") == "boom":
            raise RuntimeError("simulated processing failure")
        return original(*args, **kwargs)

    recorder.record_external_event = fail_boom
    processed = recorder.drain_external_event_inbox()

    assert len(processed) == 1
    retained = [json.loads(line) for line in inbox.read_text(encoding="utf-8").splitlines()]
    assert [item["content"] for item in retained] == ["boom"]

    recorder.record_external_event = original
    retried = recorder.drain_external_event_inbox()

    assert len(retried) == 1
    assert retried[0]["content"] == "boom"
    assert not inbox.exists()


def test_malformed_json_is_logged_and_not_retained(tmp_path, caplog):
    recorder = DailyBehaviorRecorder(tmp_path)
    inbox = recorder.data_dir / "external_event_inbox.jsonl"
    inbox.write_text("{broken\n", encoding="utf-8")
    caplog.set_level("WARNING")

    assert recorder.drain_external_event_inbox() == []

    assert not inbox.exists()
    assert "JSON 永久损坏" in caplog.text
