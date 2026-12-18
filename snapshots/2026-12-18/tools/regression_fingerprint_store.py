"""R5 指纹分片的加载、重复检测、跨进程锁与定向合并。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from baseline_shard_store import atomic_json, write_lock
from regression_manifest_store import fingerprint_group_for


def load_shards(directory: Path) -> tuple[dict[str, Any], list[str]]:
    fingerprints: dict[str, Any] = {}
    errors: list[str] = []
    for path in sorted(directory.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            entries = payload.get("fingerprints", {})
            if payload.get("schema_version") != 2 or not isinstance(entries, dict):
                msg = "schema_version/fingerprints 非法"
                raise ValueError(msg)
            for name, entry in entries.items():
                if name in fingerprints:
                    msg = f"跨分片重复资产: {name}"
                    raise ValueError(msg)
                fingerprints[name] = entry
        except (OSError, ValueError) as exc:
            errors.append(f"R5 分片损坏：{path.name}: {exc}")
    return fingerprints, errors


def _group_changes(payload: dict[str, Any], selected: set[str] | None) -> tuple[dict[str, dict[str, Any]], set[str]]:
    grouped: dict[str, dict[str, Any]] = {}
    selected_groups: set[str] = set()
    for name, entry in payload["fingerprints"].items():
        group = fingerprint_group_for(name)
        if selected is not None and name not in selected:
            continue
        if selected is not None:
            selected_groups.add(group)
        grouped.setdefault(group, {})[name] = entry
    if selected is not None:
        selected_groups.update(fingerprint_group_for(name) for name in selected)
    else:
        selected_groups.update(grouped)
    return grouped, selected_groups


def _removable_names(existing: set[str], selected: set[str] | None,
                     current: set[str], confirm: bool) -> tuple[set[str], set[str]]:
    evaporated = existing - current
    if not confirm:
        return set(), evaporated
    removable = evaporated if selected is None else selected & evaporated
    return removable, evaporated - removable


def _record_entry_changes(existing: dict[str, Any], entries: dict[str, Any],
                          report: dict[str, list[str]]) -> None:
    for name, entry in entries.items():
        if name not in existing:
            report["added"].append(name)
        elif existing[name] != entry:
            report["modified"].append(name)


def _merge_group(path: Path, entries: dict[str, Any], selected: set[str] | None,
                 current_names: set[str], confirm_deletions: bool,
                 report: dict[str, list[str]]) -> dict[str, Any]:
    existing: dict[str, Any] = {}
    if path.exists():
        existing = json.loads(path.read_text(encoding="utf-8")).get("fingerprints", {})
    removable, preserved = _removable_names(
        set(existing), selected, current_names, confirm_deletions)
    report["deleted"].extend(sorted(removable))
    report["preserved_evaporated"].extend(sorted(preserved))
    merged = {name: entry for name, entry in existing.items() if name not in removable}
    _record_entry_changes(existing, entries, report)
    merged.update(entries)
    return merged


def save_shards(
    payload: dict[str, Any],
    directory: Path,
    lock_root: Path,
    selected: set[str] | None = None,
    confirm_deletions: bool = False,
) -> dict[str, Any]:
    """全量或定向更新；删除范围仅限全集（或 selected）内明确消失的资产。"""
    directory.mkdir(parents=True, exist_ok=True)
    grouped, selected_groups = _group_changes(payload, selected)
    if selected is None:
        selected_groups.update(path.stem for path in directory.glob("*.json"))
    current_names = set(payload["fingerprints"])
    report: dict[str, Any] = {
        "groups_updated": 0, "added": [], "modified": [],
        "deleted": [], "preserved_evaporated": [],
    }
    with write_lock(lock_root, "regression-fingerprints"):
        for group in sorted(selected_groups):
            path = directory / f"{group}.json"
            entries = grouped.get(group, {})
            merged = _merge_group(path, entries, selected, current_names,
                                  confirm_deletions, report)
            if not merged and path.exists():
                path.unlink()
            elif merged:
                atomic_json(path, {
                    "schema_version": 2, "group": group,
                    "fingerprints": dict(sorted(merged.items())),
                })
            report["groups_updated"] += 1
    for key in ("added", "modified", "deleted", "preserved_evaporated"):
        report[key] = sorted(set(report[key]))
    return report
