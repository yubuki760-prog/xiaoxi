"""基线分片通用存储：稳定所有权、重复检测、跨进程锁与原子更新。"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import time
import uuid
from collections.abc import Generator
from contextlib import contextmanager, suppress
from pathlib import Path
from typing import Any


class ShardError(ValueError):
    pass


def owner_for(path: str, kind: str = "file_size") -> str:
    top = path.split("/", 1)[0]
    if kind == "code_quality":
        tool = path.split("|", 1)[0]
        return tool or "other"
    return top if top in {"core", "tests", "tools", "plugins", "shared", "launcher"} else "root"


def shard_filename(owner: str) -> str:
    safe = "".join(char if char.isalnum() or char in {"-", "_"} else "_" for char in owner)
    return f"{safe}.json"


@contextmanager
def write_lock(root: Path, name: str, timeout: float = 30.0) -> Generator[None, None, None]:
    lock_dir = root / "test_output" / "baseline_locks"
    lock_dir.mkdir(parents=True, exist_ok=True)
    path = lock_dir / f"{hashlib.sha256(name.encode()).hexdigest()[:20]}.lock"
    deadline = time.monotonic() + timeout
    with path.open("a+b") as handle:
        try:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                while True:
                    try:
                        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
                        break
                    except OSError:
                        if time.monotonic() >= deadline:
                            msg = f"基线分片锁繁忙: {name}"
                            raise ShardError(msg) from None
                        time.sleep(0.1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            yield
        finally:
            if os.name == "nt":
                import msvcrt

                handle.seek(0)
                with suppress(OSError):
                    msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl

                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def atomic_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{os.getpid()}.{uuid.uuid4().hex}.tmp")
    try:
        temporary.write_text(json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        for attempt in range(5):
            try:
                os.replace(temporary, path)
                break
            except PermissionError:
                if attempt == 4:
                    raise
                time.sleep(0.02 * 2 ** attempt)
    finally:
        if temporary.exists():
            temporary.unlink(missing_ok=True)


def _read_shard(path: Path) -> dict[str, Any]:
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        msg = f"基线分片损坏: {path.name}: {exc}"
        raise ShardError(msg) from exc
    if not isinstance(payload, dict) or payload.get("schema_version") != 2:
        msg = f"基线分片 schema 不受支持: {path.name}"
        raise ShardError(msg)
    if not isinstance(payload.get("entries"), dict):
        msg = f"基线分片 entries 必须是对象: {path.name}"
        raise ShardError(msg)
    return payload


def _merge_entries(entries: dict[str, Any], incoming: dict[str, Any]) -> None:
    for key, entry in incoming.items():
        if key in entries:
            msg = f"基线条目跨分片重复: {key}"
            raise ShardError(msg)
        entries[key] = entry


def load_shards(
    directory: Path,
    *,
    legacy_path: Path | None = None,
    legacy_key: str = "files",
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    """返回 (metadata, entries)；目录存在时为权威，禁止旧总账双源合并。"""
    if directory.exists():
        entries: dict[str, Any] = {}
        metadata: dict[str, Any] = {}
        files = sorted(directory.glob("*.json"))
        if not files:
            msg = f"基线分片目录为空: {directory}"
            raise ShardError(msg)
        for path in files:
            payload = _read_shard(path)
            metadata.update({key: value for key, value in payload.items() if key != "entries"})
            _merge_entries(entries, payload.get("entries", {}))
        return metadata, entries
    if legacy_path and legacy_path.is_file():
        payload = json.loads(legacy_path.read_text(encoding="utf-8"))
        return payload, payload.get(legacy_key, payload)
    return {}, {}


def write_shards(
    directory: Path,
    entries: dict[str, Any],
    *,
    kind: str,
    metadata: dict[str, Any] | None = None,
) -> list[Path]:
    grouped: dict[str, dict[str, Any]] = {}
    for key, entry in sorted(entries.items()):
        grouped.setdefault(owner_for(key, kind), {})[key] = entry
    written = []
    for owner, values in sorted(grouped.items()):
        path = directory / shard_filename(owner)
        payload = {
            "schema_version": 2,
            "kind": kind,
            "owner": owner,
            "description": "按所有权分片的基线；禁止跨分片重复登记或借搬家重置棘轮。",
            **(metadata or {}),
            "entries": dict(sorted(values.items())),
        }
        atomic_json(path, payload)
        written.append(path)
    return written


def _write_owner_shard(directory: Path, owner: str, values: dict[str, Any], kind: str) -> Path:
    path = directory / shard_filename(owner)
    if not values:
        if path.exists():
            path.unlink()
        return path
    payload = {
        "schema_version": 2,
        "kind": kind,
        "owner": owner,
        "description": "按所有权分片的基线；禁止跨分片重复登记或借搬家重置棘轮。",
        "entries": dict(sorted(values.items())),
    }
    atomic_json(path, payload)
    return path


def _removed_keys(changes: dict[str, Any], remove: set[str] | None) -> set[str]:
    removed = set(remove or ())
    for key, value in changes.items():
        if value is None:
            removed.add(key)
    return removed


def _owners(keys: set[str], kind: str) -> set[str]:
    return {owner_for(key, kind) for key in keys}


def _prefix_stale_keys(latest: dict[str, Any], changes: dict[str, Any],
                       prefixes: tuple[str, ...]) -> set[str]:
    stale: set[str] = set()
    for key in latest:
        if key.startswith(prefixes) and key not in changes:
            stale.add(key)
    return stale


def _merge_latest(latest: dict[str, Any], changes: dict[str, Any], remove: set[str] | None,
                  replace_prefixes: tuple[str, ...], kind: str) -> tuple[dict[str, Any], set[str]]:
    removed = _removed_keys(changes, remove)
    touched = _owners(set(changes) | removed, kind)
    if replace_prefixes:
        replaced = _prefix_stale_keys(latest, changes, replace_prefixes)
        removed.update(replaced)
        touched.update(_owners(replaced, kind))
    merged = {key: value for key, value in latest.items() if key not in removed}
    merged.update({key: value for key, value in changes.items() if value is not None})
    return merged, touched


def update_shards(
    directory: Path,
    changes: dict[str, Any],
    *,
    kind: str,
    lock_root: Path,
    remove: set[str] | None = None,
    replace_prefixes: tuple[str, ...] = (),
) -> list[Path]:
    """锁内重读最新条目并合并；值为 None 或位于 remove 表示显式删除。

    只重写受影响 owner 的分片，其他分片保持字节不变。调用方必须先完成
    增长/真实性校验，不能把本函数当作绕过棘轮的更新通道。
    """
    written: list[Path] = []
    with write_lock(lock_root, f"baseline:{kind}"):
        _metadata, latest = load_shards(directory)
        merged, touched = _merge_latest(latest, changes, remove, replace_prefixes, kind)
        for owner in sorted(touched):
            values = {key: value for key, value in merged.items() if owner_for(key, kind) == owner}
            written.append(_write_owner_shard(directory, owner, values, kind))
    return written


def _migration_module() -> Any:
    import importlib.util

    sys.modules.setdefault("baseline_shard_store", sys.modules[__name__])
    path = Path(__file__).with_name("baseline_legacy_migration.py")
    spec = importlib.util.spec_from_file_location("baseline_legacy_migration", path)
    if spec is None or spec.loader is None:
        msg = "无法加载 baseline_legacy_migration"
        raise ImportError(msg)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def export_legacy(*args: Any, **kwargs: Any) -> Path:
    return _migration_module().export_legacy(*args, **kwargs)


def migrate_legacy(*args: Any, **kwargs: Any) -> list[Path]:
    try:
        return _migration_module().migrate_legacy(*args, **kwargs)
    except ValueError as exc:
        if exc.__class__.__name__ == "ShardError":
            raise ShardError(str(exc)) from exc
        raise
