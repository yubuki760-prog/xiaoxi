"""模型下载不得把残缺或重复拼接的 GGUF 当完整文件。"""
from __future__ import annotations

from email.message import Message

import pytest

from launcher import model_manager as mm


class FakeResponse:
    def __init__(self, body: bytes, status: int = 200, headers: dict | None = None):
        self.body = body
        self.status = status
        self.headers = Message()
        for key, value in (headers or {}).items():
            self.headers[key] = str(value)
        self.closed = False

    def read(self, size: int = -1) -> bytes:
        if size < 0:
            size = len(self.body)
        chunk, self.body = self.body[:size], self.body[size:]
        return chunk

    def close(self) -> None:
        self.closed = True


def test_existing_dest_smaller_than_expected_is_not_complete(tmp_path):
    dest = tmp_path / "model.gguf"
    dest.write_bytes(b"x" * 980)

    assert mm._already_complete(dest, 1000, None) is False


def test_stream_download_rejects_truncated_final_payload(tmp_path, monkeypatch):
    dest = tmp_path / "model.gguf"
    resp = FakeResponse(b"x" * 990, headers={"Content-Length": "990"})
    monkeypatch.setattr(mm, "_open_for_download", lambda *a, **k: resp)

    with pytest.raises(RuntimeError, match="下载不完整"):
        mm._stream_download("https://example.invalid/m.gguf", dest, expected=1000)

    assert not dest.exists()
    assert (tmp_path / "model.gguf.part").is_file()


def test_resume_full_200_response_replaces_part_instead_of_appending(tmp_path, monkeypatch):
    dest = tmp_path / "model.gguf"
    part = tmp_path / "model.gguf.part"
    part.write_bytes(b"old-prefix-")
    full_body = b"complete-model-bytes"
    resp = FakeResponse(full_body, status=200, headers={"Content-Length": str(len(full_body))})
    requests = []

    def fake_open(req, **kwargs):
        requests.append(req)
        return resp

    monkeypatch.setattr(mm, "_open_for_download", fake_open)

    result = mm._stream_download(
        "https://example.invalid/m.gguf", dest, expected=len(full_body)
    )

    assert result.read_bytes() == full_body
    assert not part.exists()
    assert requests[0].get_header("Range") == "bytes=11-"


def test_resume_partial_206_response_appends_and_completes(tmp_path, monkeypatch):
    dest = tmp_path / "model.gguf"
    part = tmp_path / "model.gguf.part"
    prefix = b"prefix-"
    suffix = b"-suffix"
    part.write_bytes(prefix)
    total = len(prefix) + len(suffix)
    resp = FakeResponse(
        suffix,
        status=206,
        headers={
            "Content-Length": str(len(suffix)),
            "Content-Range": f"bytes {len(prefix)}-{total - 1}/{total}",
        },
    )
    monkeypatch.setattr(mm, "_open_for_download", lambda *a, **k: resp)

    result = mm._stream_download("https://example.invalid/m.gguf", dest, expected=total)

    assert result.read_bytes() == prefix + suffix


def test_download_model_rejects_path_traversal_file(tmp_path):
    item = {
        "source": "hf",
        "repo": "example/model",
        "file": "../../outside.gguf",
        "size": 1,
    }

    with pytest.raises(RuntimeError, match="非法模型文件名"):
        mm.download_model(item, dest_dir=tmp_path)

    assert not (tmp_path.parent / "outside.gguf").exists()


def test_stream_download_checks_response_length_when_expected_unknown(tmp_path, monkeypatch):
    dest = tmp_path / "model.gguf"
    resp = FakeResponse(b"short", headers={"Content-Length": "10"})
    monkeypatch.setattr(mm, "_open_for_download", lambda *a, **k: resp)

    with pytest.raises(RuntimeError, match="下载不完整"):
        mm._stream_download("https://example.invalid/m.gguf", dest, expected=0)

    assert not dest.exists()


def test_public_download_entry_writes_exact_gguf_bytes_offline(tmp_path, monkeypatch):
    body = b"GGUF-test-body" * 32
    resp = FakeResponse(body, headers={"Content-Length": str(len(body))})
    monkeypatch.setattr(mm, "_open_for_download", lambda *a, **k: resp)
    progress: list[tuple[int, int]] = []
    item = {
        "source": "hf",
        "repo": "example/model",
        "file": "model-Q4_K_M.gguf",
        "size": len(body),
    }

    path = mm.download_model(
        item,
        dest_dir=tmp_path,
        progress=lambda done, total: progress.append((done, total)),
    )

    assert path == tmp_path / "model-Q4_K_M.gguf"
    assert path.read_bytes() == body
    assert progress[-1][0] == len(body)
    assert not (tmp_path / "model-Q4_K_M.gguf.part").exists()
