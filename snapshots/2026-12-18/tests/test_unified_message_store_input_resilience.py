"""P339: public message-store APIs reject malformed input without raising."""

from __future__ import annotations

from core.unified_message_store import UnifiedMessageStore, classify_message


def _store(tmp_path):
    return UnifiedMessageStore(tmp_path / "messages.db")


def test_classify_non_string_content_and_role():
    assert classify_message(None, "user") == "user_chat"
    assert classify_message(["你好"], None) == "user_chat"
    assert classify_message("请修改大纲", "assistant") == "assistant_reply"


def test_append_none_or_non_string_content_returns_invalid_id(tmp_path):
    store = _store(tmp_path)

    assert store.append_message("t", "user", None) == -1
    assert store.append_message("t", "user", 123) == -1
    assert store.load_history("t") == []


def test_append_non_string_role_is_normalized(tmp_path):
    store = _store(tmp_path)

    message_id = store.append_message("t", None, "你好")

    assert message_id > 0
    assert store.load_history("t")[0]["role"] == ""


def test_search_non_string_keyword_and_bad_limit_return_empty(tmp_path):
    store = _store(tmp_path)
    store.append_message("t", "user", "主角出场")

    assert store.search_messages("t", None) == []
    assert store.search_messages("t", ["主角"]) == []
    assert len(store.search_messages("t", "主角", limit=None)) == 1


def test_load_recent_and_context_bad_limit_use_safe_default(tmp_path):
    store = _store(tmp_path)
    store.append_message("t", "user", "你好")

    assert len(store.load_recent("t", limit="bad")) == 1
    assert len(store.load_context_window("t", max_recent=None)) == 1
    assert len(store.load_recent("t", limit=1)) == 1


def test_save_history_non_list_returns_false(tmp_path):
    store = _store(tmp_path)

    assert store.save_history("t", None) is False
    assert store.save_history("t", "bad") is False


def test_save_history_filters_bad_rows_and_persists_valid_roundtrip(tmp_path):
    store = _store(tmp_path)

    assert store.save_history("t", [None, {"role": 1, "content": "x"}, {"role": "user", "content": "你好"}])

    rows = store.load_history("t")
    assert [(row["role"], row["content"]) for row in rows] == [("user", "你好")]
    assert store.save_history("t", [{"role": "user", "content": "你好"}, {"role": "assistant", "content": "回复"}])
    assert len(store.load_history("t")) == 2
