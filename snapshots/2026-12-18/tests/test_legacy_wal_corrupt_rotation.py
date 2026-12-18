"""WAL rotation must preserve corrupt bytes for evidence and retain valid lines."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, cast

from core import enhanced_event_bus as eeb


class DummyBus:
    def __init__(self) -> None:
        self._wal_rotation_lock = threading.Lock()


def _wal(tmp_path: Path, monkeypatch, payload: bytes) -> Path:
    monkeypatch.setattr(eeb, "WAL_ROTATION_THRESHOLD_BYTES", 1)
    path = tmp_path / "event_bus.wal"
    path.write_bytes(payload)
    return path


def test_non_utf8_line_is_quarantined_and_valid_recent_lines_retained(tmp_path: Path, monkeypatch) -> None:
    corrupt = b'{"id": "bad"}\n\xff\xfe broken\n'
    old = b'{"id": "old"}\n'
    recent = b'{"id": "recent"}\n'
    path = _wal(tmp_path, monkeypatch, old + corrupt + recent)

    eeb.EnhancedEventBus._rotate_wal_file(cast(Any, DummyBus()), path, keep_lines=1)

    assert path.read_bytes() == recent
    evidence = list(tmp_path.glob("event_bus.wal.corrupt-*.bin"))
    assert len(evidence) == 1
    assert b"\xff\xfe broken" in evidence[0].read_bytes()


def test_corrupt_only_rotation_preserves_all_valid_lines(tmp_path: Path, monkeypatch) -> None:
    first = b'{"id": "first"}\n'
    second = b'{"id": "second"}\n'
    path = _wal(tmp_path, monkeypatch, first + b"\xff broken\n" + second)

    eeb.EnhancedEventBus._rotate_wal_file(cast(Any, DummyBus()), path, keep_lines=5000)

    assert path.read_bytes() == first + second


def test_valid_wal_rotation_unchanged(tmp_path: Path, monkeypatch) -> None:
    path = _wal(tmp_path, monkeypatch, b'{"id": 1}\n{"id": 2}\n')

    eeb.EnhancedEventBus._rotate_wal_file(cast(Any, DummyBus()), path, keep_lines=1)

    assert path.read_text(encoding="utf-8").splitlines() == ['{"id": 2}']
    assert list(tmp_path.glob("*.corrupt-*.bin")) == []
