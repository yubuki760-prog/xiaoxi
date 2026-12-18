"""Env upsert must not destroy unreadable configuration or inject new keys."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, cast

import pytest

from shared import env_file


def test_unreadable_existing_env_aborts_before_replace(tmp_path, monkeypatch):
    root = tmp_path
    original = "OPENAI_API_KEY=keep-me\nLOCAL_GGUF_MODEL_PATH=C:/models/a.gguf\n"
    (root / ".env").write_text(original, encoding="utf-8")
    real_read_text = Path.read_text

    def fail_read(self, *args, **kwargs):
        if self.name == ".env":
            error = PermissionError("denied")
            raise error
        return real_read_text(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", fail_read)

    with pytest.raises(OSError, match="denied"):
        env_file.upsert_env(root, {"LOCAL_GGUF_CTX_SIZE": "8192"})

    monkeypatch.undo()
    assert (root / ".env").read_text(encoding="utf-8") == original
    assert not list(root.glob(".env_*.tmp"))


@pytest.mark.parametrize("value", ["bad\nINJECTED_KEY=pwned", "bad\rINJECTED_KEY=pwned"])
def test_newline_value_is_rejected_without_writing(tmp_path, value):
    original = "OPENAI_API_KEY=keep-me\n"
    (tmp_path / ".env").write_text(original, encoding="utf-8")

    with pytest.raises(ValueError, match="换行"):
        env_file.upsert_env(tmp_path, {"LOCAL_GGUF_MODEL_PATH": value})

    assert (tmp_path / ".env").read_text(encoding="utf-8") == original
    assert not list(tmp_path.glob(".env_*.tmp"))


def test_non_string_value_is_rejected(tmp_path):
    with pytest.raises(TypeError):
        env_file.upsert_env(tmp_path, cast(Any, {"LOCAL_GGUF_CTX_SIZE": 8192}))

    assert not (tmp_path / ".env").exists()


def test_comments_duplicates_unknown_lines_and_delete_are_preserved(tmp_path):
    original = "# heading\nOPENAI_API_KEY=old\nOPENAI_API_KEY=duplicate\nUNKNOWN=keep\n"
    (tmp_path / ".env").write_text(original, encoding="utf-8")

    written = env_file.upsert_env(tmp_path, {
        "OPENAI_API_KEY": "new",
        "LOCAL_GGUF_MODEL_PATH": "C:/models/a b.gguf",
        "UNKNOWN": None,
    })

    text = (tmp_path / ".env").read_text(encoding="utf-8")
    assert text.startswith("# heading\nOPENAI_API_KEY=new\n")
    assert "OPENAI_API_KEY=duplicate" not in text
    assert "UNKNOWN" not in text
    assert "LOCAL_GGUF_MODEL_PATH=C:/models/a b.gguf" in text
    assert written["OPENAI_API_KEY"] == "new"
    assert "UNKNOWN" not in written


def test_missing_file_can_be_created(tmp_path):
    result = env_file.upsert_env(tmp_path, {"LOCAL_GGUF_CTX_SIZE": "8192"})

    assert result == {"LOCAL_GGUF_CTX_SIZE": "8192"}
    assert env_file.read_env(tmp_path)["LOCAL_GGUF_CTX_SIZE"] == "8192"


def test_invalid_key_is_still_ignored(tmp_path):
    result = env_file.upsert_env(tmp_path, {"lowercase_key": "ignored"})

    assert result == {}
    assert env_file.read_env(tmp_path) == {}


def test_invalid_utf8_is_not_overwritten(tmp_path):
    path = tmp_path / ".env"
    path.write_bytes(b"OPENAI_API_KEY=keep\n\xff\xfe")

    with pytest.raises(OSError, match="UTF-8"):
        env_file.upsert_env(tmp_path, {"LOCAL_GGUF_CTX_SIZE": "8192"})

    assert path.read_bytes() == b"OPENAI_API_KEY=keep\n\xff\xfe"


@pytest.mark.skipif(os.name != "nt", reason="Windows read-only attribute")
def test_readonly_existing_file_write_failure_keeps_content(tmp_path):
    path = tmp_path / ".env"
    original = "OPENAI_API_KEY=keep\n"
    path.write_text(original, encoding="utf-8")
    os.chmod(path, 0o444)
    try:
        with pytest.raises(PermissionError):
            env_file.upsert_env(tmp_path, {"LOCAL_GGUF_CTX_SIZE": "8192"})
        assert path.read_text(encoding="utf-8") == original
    finally:
        os.chmod(path, 0o644)
