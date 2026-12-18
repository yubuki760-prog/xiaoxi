"""Writability probe must not overwrite the fixed-name user file or leave garbage."""

from __future__ import annotations

from core.paths import PathValidator


def test_existing_write_test_tmp_is_not_truncated(tmp_path) -> None:
    probe = tmp_path / ".write_test_tmp"
    probe.write_text("user data", encoding="utf-8")

    assert PathValidator.is_writable(tmp_path) is True

    assert probe.read_text(encoding="utf-8") == "user data"
    leftovers = [p.name for p in tmp_path.iterdir() if p.name.startswith(".write_test_")]
    assert leftovers == [".write_test_tmp"]


def test_missing_directory_remains_not_writable(tmp_path) -> None:
    missing = tmp_path / "not-created"

    assert PathValidator.is_writable(missing) is False
    assert not missing.exists()
