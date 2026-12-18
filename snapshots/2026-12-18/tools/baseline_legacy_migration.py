"""旧单文件基线与分片之间的显式迁移、非破坏导出。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from baseline_shard_store import (
    ShardError,
    atomic_json,
    load_shards,
    write_lock,
    write_shards,
)


def export_legacy(
    directory: Path,
    legacy_path: Path,
    *,
    kind: str,
    lock_root: Path,
    legacy_key: str | None = "files",
) -> Path:
    """导出合并旧格式；不删除分片或归档，不建立双源读取。"""
    with write_lock(lock_root, f"baseline:{kind}"):
        _metadata, entries = load_shards(directory)
        payload: Any = {legacy_key: entries} if legacy_key else entries
        atomic_json(legacy_path, payload)
    return legacy_path


def migrate_legacy(
    legacy_path: Path,
    directory: Path,
    *,
    kind: str,
    archive_dir: Path,
    legacy_key: str = "files",
) -> list[Path]:
    if directory.exists() and any(directory.glob("*.json")):
        msg = f"分片已存在，拒绝从旧总账覆盖: {directory}"
        raise ShardError(msg)
    payload = json.loads(legacy_path.read_text(encoding="utf-8"))
    entries = payload.get(legacy_key, payload)
    with write_lock(legacy_path.parent, f"migrate:{kind}"):
        written = write_shards(directory, entries, kind=kind)
        archive_dir.mkdir(parents=True, exist_ok=True)
        archive = archive_dir / f"{legacy_path.name}.pre_shard_20261207"
        if legacy_path.exists() and not archive.exists():
            legacy_path.replace(archive)
        pointer = legacy_path.with_suffix(legacy_path.suffix + ".sharded.json")
        atomic_json(pointer, {
            "schema_version": 2, "kind": kind, "directory": directory.name,
            "archive": str(archive), "entry_count": len(entries),
        })
    return written
