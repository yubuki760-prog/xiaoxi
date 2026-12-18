"""session doctor 健康分区的回归：协调文档故障不能误标 ledger。"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from tools import session_audit


class _FakeStore:
    def __init__(self, tmp_path: Path, *, documents_ok: bool = True) -> None:
        self.home = tmp_path
        self.sessions_dir = tmp_path / "sessions"
        self.sessions_dir.mkdir()
        self.documents_path = tmp_path / "documents.json"
        self.documents_path.write_text("{}", encoding="utf-8")
        self.documents_ok = documents_ok

    def read_documents(self) -> dict[str, Any]:
        if not self.documents_ok:
            message = "documents.json 损坏"
            raise ValueError(message)
        return {}

    def active_claims(self) -> list[dict[str, Any]]:
        return []


def test_documents_failure_does_not_degrade_ledger(tmp_path):
    store = _FakeStore(tmp_path, documents_ok=False)

    report = session_audit.doctor(store, lambda: {"ok": True})

    assert report["ok"] is False
    assert report["ledger"] == "available"
    assert any("documents.json" in error for error in report["errors"])


def test_ledger_failure_is_reported_separately(tmp_path):
    store = _FakeStore(tmp_path)

    def broken_ledger() -> None:
        message = "ledger unavailable"
        raise OSError(message)

    report = session_audit.doctor(store, broken_ledger)

    assert report["ok"] is False
    assert report["ledger"] == "degraded"
    assert report["errors"] == ["ledger unavailable"]
