"""P30：基线分片结构校验与同进程原子写入竞争回归。"""
from __future__ import annotations

import importlib.util
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _load_shard_store():
    path = ROOT / "tools" / "baseline_shard_store.py"
    spec = importlib.util.spec_from_file_location("baseline_shard_store_legacy_p30", path)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


shards = _load_shard_store()


@pytest.mark.parametrize("entries", [None, [], "bad", 1, ...])
def test_invalid_entries_fail_closed_with_shard_error(tmp_path, entries):
    directory = tmp_path / "parts"
    directory.mkdir()
    payload = {"schema_version": 2, "kind": "file_size", "owner": "core"}
    if entries is not ...:
        payload["entries"] = entries
    (directory / "core.json").write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(shards.ShardError, match="entries 必须是对象"):
        shards.load_shards(directory)


def test_same_process_atomic_writes_have_distinct_temp_files(tmp_path, monkeypatch):
    path = tmp_path / "core.json"
    barrier = threading.Barrier(2)
    original_write_text = Path.write_text
    temp_names = []

    def synchronized_write_text(self, data, *args, **kwargs):
        if self.parent == path.parent and self.name.startswith(f".{path.name}."):
            temp_names.append(self.name)
        result = original_write_text(self, data, *args, **kwargs)
        if self.parent == path.parent and self.name.startswith(f".{path.name}."):
            barrier.wait(timeout=5)
        return result

    monkeypatch.setattr(Path, "write_text", synchronized_write_text)

    def write_payload(worker):
        shards.atomic_json(path, {"worker": worker})

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(write_payload, worker) for worker in range(2)]
        for future in futures:
            future.result(timeout=10)

    assert len(temp_names) == 2
    assert len(set(temp_names)) == 2, f"并发写入复用了临时文件: {temp_names}"
    assert json.loads(path.read_text(encoding="utf-8"))["worker"] in {0, 1}
    assert not list(tmp_path.glob("*.tmp"))
    assert not list(tmp_path.glob(f".{path.name}.*.tmp"))
