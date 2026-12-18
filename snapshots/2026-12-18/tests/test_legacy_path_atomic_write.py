"""Atomic text writes to one target must not share a temporary filename."""

from __future__ import annotations

import threading
from pathlib import Path

from core.path_utils import write_text_file


def test_concurrent_atomic_writes_both_succeed_and_leave_no_tmp(tmp_path: Path, monkeypatch) -> None:
    target = tmp_path / "state.json"
    barrier = threading.Barrier(2)
    original_replace = Path.replace

    def synchronized_replace(temp_path: Path, destination: Path) -> Path:
        if temp_path.parent == tmp_path and temp_path.suffix == ".tmp":
            barrier.wait(timeout=5)
        return original_replace(temp_path, destination)

    monkeypatch.setattr(Path, "replace", synchronized_replace)
    results: list[tuple[bool, str]] = []

    def writer(content: str) -> None:
        barrier.wait(timeout=5)
        results.append(write_text_file(target, content))

    threads = [threading.Thread(target=writer, args=(payload,)) for payload in ("A" * 1000, "B" * 1000)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=10)

    assert all(not thread.is_alive() for thread in threads)
    assert len(results) == 2
    assert all(ok for ok, _ in results), results
    assert target.read_text(encoding="utf-8") in {"A" * 1000, "B" * 1000}
    assert not list(tmp_path.glob("*.tmp"))
