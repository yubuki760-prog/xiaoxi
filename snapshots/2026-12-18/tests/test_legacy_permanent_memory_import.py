"""Permanent rule imports must be idempotent and report failed entries honestly."""

from __future__ import annotations

import json

import pytest

from core.permanent_memory import PermanentMemory


@pytest.fixture
def memory(tmp_path, monkeypatch):
    import core.permanent_memory as module

    db_path = tmp_path / "rules.db"

    def get_connection(_path, timeout=30):
        import sqlite3
        return sqlite3.connect(db_path, timeout=timeout)

    monkeypatch.setattr(module, "get_db_connection", get_connection)
    monkeypatch.setattr(module, "close_db_connection", lambda _path: None)
    instance = object.__new__(PermanentMemory)
    instance.log_callback = None
    instance.db_path = str(db_path)
    import threading
    instance._db_lock = threading.Lock()
    instance._init_database()
    return instance


def test_blank_rule_is_rejected(memory):
    result = memory.add_rule("   ")

    assert result["success"] is False
    assert memory.get_active_rules() == []


def test_reimport_same_rule_does_not_duplicate(memory, tmp_path):
    export = tmp_path / "rules.json"
    export.write_text(json.dumps([
        {"rule": "以后所有章节先核对人物设定", "source": "user", "category": "writing"}
    ], ensure_ascii=False), encoding="utf-8")

    first = memory.import_rules(str(export))
    second = memory.import_rules(str(export))

    assert first["success"] is True
    assert first["count"] == 1
    assert second["success"] is True
    assert second["created"] == 0
    assert len(memory.get_active_rules()) == 1


def test_import_non_dict_entry_is_rejected_not_counted(memory, tmp_path):
    export = tmp_path / "bad.json"
    export.write_text(json.dumps(["not-an-object", {"rule": "有效规则"}]), encoding="utf-8")

    result = memory.import_rules(str(export))

    assert result["success"] is True
    assert result["count"] == 1
    assert result["rejected"] == 1
    assert len(memory.get_active_rules()) == 1
