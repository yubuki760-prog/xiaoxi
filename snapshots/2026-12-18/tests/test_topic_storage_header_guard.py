"""运行中数据库损坏不得被 SQLite 当空库覆盖，话题接口应回退 JSON。"""
from __future__ import annotations

from core import topic_manager as topic_module
from core.topic_manager import TopicManager


def test_runtime_corruption_switches_save_and_list_to_json(tmp_path, monkeypatch):
    storage = tmp_path / "topics"
    storage.mkdir()
    monkeypatch.setattr(topic_module, "TOPIC_STORAGE_DIR", storage)
    manager = TopicManager(log_callback=lambda *_args, **_kwargs: None)
    db = storage / "unified_messages.db"
    db.write_bytes(b"corrupt-database-not-sqlite")
    history = [{"role": "user", "content": "运行中损坏后仍须保留"}]

    assert manager.save("runtime", history) is True
    assert manager._unified_store is None
    assert (storage / "topic_runtime.json").is_file()
    assert manager.load("runtime") == history
    assert "runtime" in manager.list_topics()


def test_empty_topic_creation_and_delete_use_json_fallback(tmp_path, monkeypatch):
    storage = tmp_path / "topics"
    storage.mkdir()
    monkeypatch.setattr(topic_module, "TOPIC_STORAGE_DIR", storage)
    manager = TopicManager(log_callback=lambda *_args, **_kwargs: None)
    manager._enter_json_fallback()

    assert manager.create_topic("empty") is True
    assert manager.load("empty") == []
    assert "empty" in manager.list_topics()
    assert manager.delete_topic("empty") is True
    assert "empty" not in manager.list_topics()
