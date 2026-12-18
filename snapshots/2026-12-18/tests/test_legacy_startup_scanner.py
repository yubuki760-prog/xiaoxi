"""Startup scans should isolate malformed records and missing optional directories."""

from __future__ import annotations

import json

import core.startup_scanner as module
from core.startup_scanner import StartupScanner


class _Memory:
    def __init__(self):
        self.seen = []

    def identify_rules_from_text(self, text):
        self.seen.append(text)
        return [text]


def _scanner(monkeypatch, tmp_path, memory=None):
    monkeypatch.setattr(module, "KNOWLEDGE_BASE_DIR", str(tmp_path))
    monkeypatch.setattr(module, "LOGS_DIR", str(tmp_path / "logs"))
    return StartupScanner(permanent_memory=memory)


def test_bad_message_does_not_abort_remaining_conversation_file(monkeypatch, tmp_path):
    memory = _Memory()
    scanner = _scanner(monkeypatch, tmp_path, memory)
    conversation = tmp_path / "conversation_demo.json"
    conversation.write_text(json.dumps({
        "messages": [
            None,
            {"role": "user"},
            {"role": "user", "content": "以后必须核对人物设定"},
        ]
    }, ensure_ascii=False), encoding="utf-8")

    result = scanner._scan_conversation_history()

    assert result["status"] == "completed"
    assert memory.seen == ["以后必须核对人物设定"]
    assert result["potential_rules_found"] == 1


def test_missing_log_directory_returns_no_logs(monkeypatch, tmp_path):
    scanner = _scanner(monkeypatch, tmp_path)
    missing = tmp_path / "absent-logs"
    monkeypatch.setattr(module, "LOGS_DIR", str(missing))

    result = scanner._scan_operation_logs()

    assert result == {"status": "no_logs"}
