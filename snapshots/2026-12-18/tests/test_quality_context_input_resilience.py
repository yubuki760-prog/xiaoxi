"""P303: malformed outline bytes/projection state must stay explicitly unavailable."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

from core.quality_context_assembler import (
    _merge_disk_outline,
    _projection_entry,
    _projection_slice,
)


def test_invalid_utf8_outline_returns_error_not_raise(tmp_path: Path) -> None:
    path = tmp_path / "machine_outline.json"
    path.write_bytes(b'{"chapters": []}\xff')
    base: dict[str, Any] = {}

    loaded, error = _merge_disk_outline(base, path)

    assert loaded is False
    assert "UnicodeDecodeError" in error


def test_projection_entry_ignores_non_list_invalidations() -> None:
    state = SimpleNamespace(
        derived_invalidations=None,
        derived_projection_status="stale",
        accepted_hash="abc",
    )

    entry = _projection_entry(state, 3, "summary")

    assert entry["status"] == "stale"
    assert entry["usable_as_current"] is False


def test_projection_slice_bad_chapter_uses_empty_state(tmp_path: Path) -> None:
    assert _projection_slice(tmp_path, "bad")["summary"]["status"] == "unknown"  # type: ignore[arg-type]
    assert _projection_slice(tmp_path, float("nan"))["summary"]["status"] == "unknown"  # type: ignore[arg-type]


def test_projection_entry_skips_non_mapping_rows() -> None:
    state = SimpleNamespace(
        derived_invalidations=[None, "bad", {"target": "facts", "status": "current"}],
        derived_projection_status="stale",
        accepted_hash="abc",
    )

    entry = _projection_entry(state, 1, "facts")

    assert entry["status"] == "current"
