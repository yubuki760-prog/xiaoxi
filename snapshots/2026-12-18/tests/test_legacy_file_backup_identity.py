"""Backup artifacts must remain distinct even within one second."""

from __future__ import annotations

from datetime import datetime

from core.file_backup import FileBackupManager


class _FixedDateTime:
    @staticmethod
    def now():
        return datetime(2026, 12, 11, 0, 0, 0)


def _manager(tmp_path, monkeypatch):
    manager = FileBackupManager.__new__(FileBackupManager)
    manager.log_callback = None
    manager.backups_dir = str(tmp_path / "backups")
    manager.db_path = str(tmp_path / "backups.db")
    import os
    os.makedirs(manager.backups_dir, exist_ok=True)
    manager._lock = __import__("threading").Lock()
    manager._init_database()
    monkeypatch.setattr("core.file_backup.datetime", _FixedDateTime)
    return manager


def test_two_backups_same_second_keep_distinct_artifacts(tmp_path, monkeypatch):
    manager = _manager(tmp_path, monkeypatch)
    source = tmp_path / "chapter.txt"
    source.write_text("first", encoding="utf-8")
    first = manager.create_backup(str(source), reason="one")
    source.write_text("second", encoding="utf-8")
    second = manager.create_backup(str(source), reason="two")

    assert first["success"] is True
    assert second["success"] is True
    assert first["backup_path"] != second["backup_path"]
    with open(first["backup_path"], encoding="utf-8") as handle:
        assert handle.read() == "first"
    with open(second["backup_path"], encoding="utf-8") as handle:
        assert handle.read() == "second"
