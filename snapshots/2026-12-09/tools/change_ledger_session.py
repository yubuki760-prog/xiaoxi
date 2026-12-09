"""change_ledger 会话基线扩展：路径规范化、指定快照 diff、保存与解析。

由 change_ledger.py 注入项目根、快照目录、扫描和哈希函数，避免复制快照逻辑。
"""
from __future__ import annotations

import json
import time
from collections.abc import Callable
from pathlib import Path

EXIT_BASELINE_MISSING = 5


def normalize_path(raw: str, root: Path) -> str:
    candidate = Path(raw.replace("\\", "/"))
    if candidate.is_absolute():
        message = f"只允许项目内相对路径: {raw}"
        raise ValueError(message)
    resolved = (root / candidate).resolve()
    try:
        resolved.relative_to(root)
    except ValueError:
        message = f"路径越出项目根: {raw}"
        raise ValueError(message) from None
    return str(resolved.relative_to(root)).replace("\\", "/")


def save_snapshot(*, root: Path, snap_dir: Path, snapshot_factory: Callable[[], dict],
                  label: str | None = None) -> dict:
    snapshot = snapshot_factory()
    if label:
        snapshot["label"] = label[:160]
    snap_dir.mkdir(parents=True, exist_ok=True)
    out = snap_dir / f"snapshot_{time.strftime('%Y%m%d_%H%M%S')}.json"
    number = 1
    while out.exists():
        number += 1
        out = snap_dir / f"snapshot_{time.strftime('%Y%m%d_%H%M%S')}_{number}.json"
    temporary = out.with_suffix(".tmp")
    temporary.write_text(json.dumps(snapshot, ensure_ascii=False), encoding="utf-8")
    temporary.replace(out)
    snapshot["path"] = str(out)
    snapshot["name"] = out.name
    return snapshot


def resolve_snapshot(ref: str, root: Path, snap_dir: Path) -> Path:
    candidate = Path(ref)
    if candidate.is_absolute() and candidate.is_file():
        return candidate
    path = snap_dir / ref
    if path.is_file():
        return path
    raise FileNotFoundError(ref)


def _filtered_files(files: dict[str, str], normalized: list[str] | None) -> dict[str, str]:
    if not normalized:
        return files
    wanted = set(normalized)
    return {key: value for key, value in files.items()
            if key in wanted or any(key.startswith(item.rstrip("/") + "/") for item in wanted)}


def diff_since(base_ref: str, *, root: Path, snap_dir: Path,
               snapshot_factory: Callable[[list[str] | None], dict],
               paths: list[str] | None = None) -> dict:
    old_path = resolve_snapshot(base_ref, root, snap_dir)
    old = json.loads(old_path.read_text(encoding="utf-8"))
    normalized = [normalize_path(item, root) for item in paths] if paths else None
    new = snapshot_factory(normalized)
    old_files = _filtered_files(old.get("files", {}), normalized)
    new_files = _filtered_files(new["files"], normalized)
    return {
        "base_snapshot": old_path.name,
        "base_taken_at": old.get("taken_at", "?"),
        "current_taken_at": new["taken_at"],
        "changed": sorted(key for key in old_files.keys() & new_files.keys()
                          if old_files[key] != new_files[key]),
        "added": sorted(new_files.keys() - old_files.keys()),
        "removed": sorted(old_files.keys() - new_files.keys()),
        "scan_scope": normalized or "watch_roots",
        "file_count": len(new_files),
    }



