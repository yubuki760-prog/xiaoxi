"""Malformed or cyclic Ollama manifests must not abort model discovery."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from shared.gguf_store import _find_nested_manifest, discover_ollama_store, scan_manifest_tags

LIB = Path("manifests") / "registry.ollama.ai" / "library"
MANIFEST_MEDIA = "application/vnd.ollama.image.manifest"


def _write_manifest(store: Path, model: str, tag: str, payload: dict) -> Path:
    path = store / LIB / model / tag
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _write_blob(store: Path, digest: str, content: bytes = b"model") -> None:
    path = store / "blobs" / digest.replace(":", "-")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content)


def _valid_manifest(digest: str = "sha256:good", size: int = 5) -> dict:
    return {
        "runner": "llamacpp",
        "layers": [{"mediaType": "application/vnd.ollama.image.model",
                    "digest": digest, "size": size}],
    }


def _make_store(tmp_path: Path) -> Path:
    store = tmp_path / "store"
    (store / "blobs").mkdir(parents=True)
    return store


@pytest.mark.parametrize("bad_manifest", [
    {"layers": [{"digest": "sha256:bad-size", "size": "not-an-integer"}]},
    {"layers": 123},
])
def test_bad_manifest_shape_does_not_hide_valid_model(tmp_path, bad_manifest) -> None:
    store = _make_store(tmp_path)
    _write_manifest(store, "aaa_bad", "latest", bad_manifest)
    _write_manifest(store, "good", "latest", _valid_manifest())
    _write_blob(store, "sha256:good")

    entries = discover_ollama_store(store)

    assert [entry["name"] for entry in entries] == ["good:latest"]
    assert entries[0]["path"].endswith("sha256-good")


def test_invalid_size_digest_still_uses_actual_blob_size(tmp_path) -> None:
    store = _make_store(tmp_path)
    manifest = _valid_manifest(digest="sha256:recoverable")
    manifest["layers"][0]["size"] = "broken"
    _write_manifest(store, "recoverable", "latest", manifest)
    _write_blob(store, "sha256:recoverable", b"x" * 1024)

    entries = discover_ollama_store(store)

    assert [entry["name"] for entry in entries] == ["recoverable:latest"]
    assert entries[0]["size_gb"] == 0.0


def test_huge_declared_size_falls_back_to_actual_blob_size(tmp_path) -> None:
    store = _make_store(tmp_path)
    manifest = _valid_manifest(digest="sha256:huge")
    manifest["layers"][0]["size"] = 10 ** 1000
    _write_manifest(store, "huge", "latest", manifest)
    _write_blob(store, "sha256:huge", b"x" * 1024)

    entries = discover_ollama_store(store)

    assert [entry["name"] for entry in entries] == ["huge:latest"]
    assert entries[0]["size_gb"] == 0.0


def test_nested_lookup_skips_broken_candidate_and_finds_later_model(tmp_path, monkeypatch) -> None:
    store = _make_store(tmp_path)
    digest = "e" * 64
    lib = store / LIB
    broken = lib / "aaa_broken"
    later = lib / "zzz_later"
    broken.mkdir(parents=True)
    later.mkdir(parents=True)
    expected = later / digest
    expected.write_text("{}", encoding="utf-8")
    real_resolve = Path.resolve

    def resolve_for_later(self, *args, **kwargs):
        if self.parent == broken:
            message = "broken symlink loop"
            raise RuntimeError(message)
        return real_resolve(self, *args, **kwargs)

    monkeypatch.setattr(Path, "resolve", resolve_for_later)

    assert _find_nested_manifest(lib, f"sha256:{digest}") == {}


def test_cyclic_nested_manifest_digest_lookup_terminates(tmp_path) -> None:
    store = _make_store(tmp_path)
    cycle_digest = "a" * 64
    pointer = {"mediaType": MANIFEST_MEDIA, "digest": f"sha256:{cycle_digest}"}
    _write_manifest(store, "root", "latest", {"layers": [pointer]})
    _write_manifest(store, "cycle", cycle_digest, {"layers": [pointer]})

    assert scan_manifest_tags("missing", [store]) is None


def test_nested_manifest_digest_lookup_still_finds_target(tmp_path) -> None:
    store = _make_store(tmp_path)
    nested_digest = "b" * 64
    pointer = {"mediaType": MANIFEST_MEDIA, "digest": f"sha256:{nested_digest}"}
    target = {"mediaType": "application/vnd.ollama.image.model",
              "digest": "sha256:wanted", "size": 1}
    _write_manifest(store, "root", "latest", {"layers": [pointer]})
    _write_manifest(store, "llamacpp", nested_digest, {"layers": [target, pointer]})

    assert scan_manifest_tags("wanted", [store]) == "root:latest"


def test_nested_digest_cannot_read_manifest_outside_model_directory(tmp_path) -> None:
    store = _make_store(tmp_path)
    outside = tmp_path / "outside.json"
    outside.write_text(json.dumps({"layers": [{
        "digest": "sha256:secret-target", "size": 1,
    }]}), encoding="utf-8")
    pointer = {"mediaType": MANIFEST_MEDIA,
               "digest": "sha256:../../../../../outside.json"}
    _write_manifest(store, "root", "latest", {"layers": [pointer]})

    assert scan_manifest_tags("secret-target", [store]) is None
