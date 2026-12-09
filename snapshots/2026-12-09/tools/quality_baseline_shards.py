"""代码质量 ratchet 基线的分片读写与合并。"""
from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any, cast

from baseline_shard_store import load_shards, update_shards, write_shards


def load_quality_baseline(path: Path, directory: Path) -> dict[str, int]:
    if directory.exists():
        _metadata, entries = load_shards(directory, legacy_key="entries")
        return cast(dict[str, int], entries)
    if not path.exists():
        return {}
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, Mapping) or not all(
        isinstance(key, str) and isinstance(value, int) and not isinstance(value, bool)
        for key, value in payload.items()
    ):
        msg = f"旧质量基线格式非法，拒绝以空基线覆盖: {path}"
        raise ValueError(msg)
    return dict(payload)


def save_quality_baseline(path: Path, directory: Path, values: dict[str, int]) -> None:
    if directory.exists():
        write_shards(directory, values, kind="code_quality")
    else:
        path.write_text(json.dumps(values, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")


def merge_gate_baseline(path: Path, directory: Path, tools_run: list[str],
                        current: dict[str, int]) -> None:
    from baseline_shard_store import write_lock

    prefixes = tuple(f"{tool}|" for tool in tools_run)
    with write_lock(path.parent.parent, "baseline:code_quality"):
        existing = load_quality_baseline(path, directory)
        merged = {key: value for key, value in existing.items() if not key.startswith(prefixes)}
        merged.update(current)
        save_quality_baseline(path, directory, merged)


def _require_successful_tools(tools_run: list[str], successful_tools: set[str] | None) -> None:
    if successful_tools is None:
        return
    failed = sorted(set(tools_run) - set(successful_tools))
    if failed:
        msg = f"以下工具未成功完成，拒绝更新/清理其质量基线前缀: {failed}"
        raise ValueError(msg)


def _update_baseline(groups: list[str], baseline_mode: bool, tools_run: list[str],
                     current: dict[str, int], path: Path, directory: Path,
                     successful_tools: set[str] | None = None) -> None:
    _require_successful_tools(tools_run, successful_tools)
    if directory.exists():
        partial = bool(groups or baseline_mode)
        prefixes = tuple(f"{tool}|" for tool in tools_run) if partial else ("",)
        update_shards(
            directory, dict(current), kind="code_quality",
            lock_root=path.parent.parent, replace_prefixes=prefixes,
        )
    elif groups or baseline_mode:
        merge_gate_baseline(path, directory, tools_run, current)
    else:
        save_quality_baseline(path, directory, current)


def apply_baseline(
    *, update: bool, check: bool, groups: list[str], baseline_mode: bool,
    tools_run: list[str], current: dict[str, int], path: Path, directory: Path,
    successful_tools: set[str] | None = None,
) -> tuple[list[dict[str, Any]], bool]:
    if update:
        _update_baseline(groups, baseline_mode, tools_run, current, path, directory,
                         successful_tools)
        return [], False
    if not check:
        return [], False
    _require_successful_tools(tools_run, successful_tools)
    if not path.exists() and not directory.exists():
        save_quality_baseline(path, directory, current)
        return [], True
    baseline = load_quality_baseline(path, directory)
    regressions = []
    for key, count in current.items():
        base = baseline.get(key, 0)
        if count > base:
            regressions.append({"key": key, "baseline": base, "current": count})
    return regressions, False
