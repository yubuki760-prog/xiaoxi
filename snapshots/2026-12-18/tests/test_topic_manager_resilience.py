from __future__ import annotations

import json
from pathlib import Path

from core import topic_manager as topic_module
from core.topic_manager import TopicManager


def _make_manager(tmp_path: Path, monkeypatch) -> tuple[TopicManager, Path]:
    storage = tmp_path / "topics"
    storage.mkdir()
    monkeypatch.setattr(topic_module, "TOPIC_STORAGE_DIR", storage)
    return TopicManager(log_callback=lambda *args, **kwargs: None), storage


def _break_runtime_sqlite(storage: Path) -> None:
    (storage / "unified_messages.db").write_bytes(b"not a sqlite database")


def _message_pairs(history: list[dict]) -> list[tuple[str, str]]:
    return [(item["role"], item["content"]) for item in history]


def test_runtime_sqlite_failure_falls_back_to_real_json(tmp_path, monkeypatch):
    manager, storage = _make_manager(tmp_path, monkeypatch)
    _break_runtime_sqlite(storage)
    history = [{"role": "user", "content": "保留这段对话"}]

    assert manager.save("demo", history) is True
    assert (storage / "topic_demo.json").is_file()
    assert manager.load("demo") == history
    assert manager.load_recent("demo", limit=1) == history
    assert "demo" in manager.list_topics()


def test_migrate_legacy_conversation_imports_and_archives_once(tmp_path, monkeypatch):
    manager, _ = _make_manager(tmp_path, monkeypatch)
    knowledge_base = tmp_path / "knowledge_base"
    knowledge_base.mkdir()
    monkeypatch.setattr(topic_module, "KNOWLEDGE_BASE_DIR", knowledge_base, raising=False)
    old = knowledge_base / "conversation_legacy.json"
    messages = [{"role": "user", "content": "旧版历史"}]
    old.write_text(json.dumps({"messages": messages}), encoding="utf-8")

    manager.migrate_legacy()

    assert _message_pairs(manager.load("legacy")) == _message_pairs(messages)
    assert not old.exists()
    assert Path(str(old) + ".migrated").is_file()


def test_migrate_legacy_does_not_overwrite_existing_topic(tmp_path, monkeypatch):
    manager, _ = _make_manager(tmp_path, monkeypatch)
    current = [{"role": "assistant", "content": "新库现有历史"}]
    assert manager.save("legacy", current) is True
    knowledge_base = tmp_path / "knowledge_base"
    knowledge_base.mkdir()
    monkeypatch.setattr(topic_module, "KNOWLEDGE_BASE_DIR", knowledge_base, raising=False)
    old = knowledge_base / "conversation_legacy.json"
    old.write_text(
        json.dumps([{"role": "user", "content": "更旧的冲突历史"}]),
        encoding="utf-8",
    )

    manager.migrate_legacy()

    assert _message_pairs(manager.load("legacy")) == _message_pairs(current)
    assert Path(str(old) + ".migrated").is_file()


def test_read_first_bad_runtime_sqlite_uses_existing_json(tmp_path, monkeypatch):
    manager, storage = _make_manager(tmp_path, monkeypatch)
    manager._init_json_fallback()
    history = [{"role": "user", "content": "JSON中已有的历史"}]
    assert manager._json_backend.save("demo", history) is True
    _break_runtime_sqlite(storage)

    assert manager.load("demo") == history
    assert "demo" in manager.list_topics()
    assert manager._unified_store is None


def test_create_and_delete_after_runtime_sqlite_failure_update_json(tmp_path, monkeypatch):
    manager, storage = _make_manager(tmp_path, monkeypatch)
    manager._init_json_fallback()
    assert manager._json_backend.save("demo", [{"role": "user", "content": "保留"}]) is True
    _break_runtime_sqlite(storage)

    assert manager.create_topic("empty") is True
    assert (storage / "topic_empty.json").is_file()
    assert manager.delete_topic("demo") is True
    assert not (storage / "topic_demo.json").exists()


def test_successful_unified_delete_removes_stale_json_copy(tmp_path, monkeypatch):
    manager, storage = _make_manager(tmp_path, monkeypatch)
    assert manager.save("demo", [{"role": "user", "content": "统一库历史"}]) is True
    manager._init_json_fallback()
    assert manager._json_backend.save("demo", [{"role": "user", "content": "旧副本"}]) is True

    assert manager.delete_topic("demo") is True

    assert not (storage / "topic_demo.json").exists()


def test_read_recent_bad_runtime_sqlite_uses_existing_json(tmp_path, monkeypatch):
    manager, storage = _make_manager(tmp_path, monkeypatch)
    manager._init_json_fallback()
    history = [{"role": "user", "content": "JSON最近消息"}]
    assert manager._json_backend.save("demo", history) is True
    _break_runtime_sqlite(storage)

    assert manager.load_recent("demo", limit=1) == history
    assert manager._unified_store is None


def test_settings_and_search_bad_runtime_sqlite_use_json(tmp_path, monkeypatch):
    manager, storage = _make_manager(tmp_path, monkeypatch)
    manager._init_json_fallback()
    history = [
        {"role": "user", "content": "主角叫林越", "type": "user_setting"},
        {"role": "user", "content": "第三章必须有反转", "type": "user_plot"},
        {"role": "assistant", "content": "好的，我记住了"},
    ]
    assert manager._json_backend.save("demo", history) is True
    _break_runtime_sqlite(storage)

    settings = manager.load_user_settings("demo")
    assert [(item["role"], item["content"]) for item in settings] == [
        ("user", "主角叫林越"),
        ("user", "第三章必须有反转"),
    ]
    assert [item["content"] for item in manager.search_messages("demo", "反转")] == [
        "第三章必须有反转"
    ]
    assert manager._unified_store is None
